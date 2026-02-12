import os
import json
import urllib.request
from datetime import datetime, timezone
import time
import hashlib
from functools import lru_cache
from state_manager import update_last_check, get_last_check, update_stat

try:
    import numpy as np
except ImportError:
    np = None

# Load configuration
config = {}
with open(os.path.join(os.path.dirname(__file__), 'config.env')) as f:
    for line in f:
        if '=' in line:
            key, value = line.strip().split('=', 1)
            config[key] = value

API_KEY = config.get('SILICON_FLOW_API_KEY')
MODEL_EMBEDDING = config.get('MODEL_EMBEDDING', 'Qwen/Qwen3-Embedding-4B')
VECTOR_INDEX = config.get('VECTOR_INDEX', 'memory/vector_index.json')
VECTOR_META = config.get('VECTOR_META', 'memory/vector_index.meta.json')
MEMORY_DIR = config.get('MEMORY_DIR', 'memory')


def now_iso():
    return datetime.now(timezone.utc).isoformat()


@lru_cache(maxsize=4096)
def parse_iso(ts):
    try:
        dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return datetime.now(timezone.utc)


def text_hash(text):
    return hashlib.sha1(text.strip().encode('utf-8')).hexdigest()


@lru_cache(maxsize=256)
def _get_embedding_cached(text):
    return tuple(get_embeddings([text])[0])


def get_embedding(text):
    return list(_get_embedding_cached(text))


def get_embeddings(texts):
    """Batch embedding request to reduce API round-trips."""
    url = "https://api.siliconflow.cn/v1/embeddings"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": MODEL_EMBEDDING,
        "input": texts
    }
    req = urllib.request.Request(url, json.dumps(data).encode('utf-8'), headers)
    with urllib.request.urlopen(req) as response:
        result = json.loads(response.read().decode('utf-8'))
        rows = sorted(result.get('data', []), key=lambda x: x.get('index', 0))
        return [row['embedding'] for row in rows]


def check_need_update():
    files = [f for f in os.listdir(MEMORY_DIR) if f.endswith('.md')]
    current_count = len(files)

    meta = load_meta()
    last_indexed_count = int(meta.get('indexed_file_count', 0) or 0)
    signatures = meta.get('file_signatures', {}) or {}

    changed_files = 0
    for filename in files:
        filepath = os.path.join(MEMORY_DIR, filename)
        try:
            st = os.stat(filepath)
            sig = f"{int(st.st_mtime)}:{st.st_size}"
            if signatures.get(filename) != sig:
                changed_files += 1
        except OSError:
            continue

    deleted_files = max(0, len(signatures) - current_count)
    new_files = max(0, current_count - last_indexed_count)

    last_sync = get_last_check('vector_sync') or 0
    time_diff = time.time() - last_sync

    print(
        f"Adaptive Check: New={new_files}, Changed={changed_files}, Deleted={deleted_files}, "
        f"Time Since Last Sync={time_diff/60:.1f}m"
    )

    if new_files >= 10:
        return True
    # Changed/deleted files should trigger reindex immediately to avoid stale search results.
    if changed_files > 0 or deleted_files > 0:
        return True
    if new_files > 0 and time_diff >= 3600:
        return True
    if last_indexed_count == 0 and current_count > 0:
        return True

    return False


def load_index():
    if os.path.exists(VECTOR_INDEX):
        with open(VECTOR_INDEX, 'r') as f:
            return json.load(f)
    return []


def save_index(index):
    with open(VECTOR_INDEX, 'w') as f:
        json.dump(index, f, ensure_ascii=False)


def load_meta():
    if os.path.exists(VECTOR_META):
        try:
            with open(VECTOR_META, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {
        'indexed_file_count': 0,
        'indexed_items': 0,
        'file_signatures': {},
        'updated_at': None
    }


def save_meta(meta):
    with open(VECTOR_META, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def index_memory(force=False):
    if not force and not check_need_update():
        print("Skipping vector sync (Adaptive Logic).")
        return

    meta = load_meta()
    prev_signatures = meta.get('file_signatures', {}) or {}

    index = load_index()

    # Current files and signatures
    memory_files = [f for f in os.listdir(MEMORY_DIR) if f.endswith('.md')]
    current_signatures = {}
    for filename in memory_files:
        filepath = os.path.join(MEMORY_DIR, filename)
        try:
            st = os.stat(filepath)
            current_signatures[filename] = f"{int(st.st_mtime)}:{st.st_size}"
        except OSError:
            continue

    # Determine changed/new/deleted files
    if force:
        changed_files = set(current_signatures.keys())
    else:
        changed_files = {
            f for f, sig in current_signatures.items()
            if prev_signatures.get(f) != sig
        }
    deleted_files = set(prev_signatures.keys()) - set(current_signatures.keys())

    # If files changed/deleted, remove stale index rows for those sources first
    if changed_files or deleted_files:
        stale_sources = changed_files | deleted_files
        index = [item for item in index if item.get('source') not in stale_sources]

    existing_hashes = set(item.get('hash') for item in index if item.get('hash'))

    count_files = 0
    count_chunks = 0
    pending = []

    for filename in sorted(changed_files):
        filepath = os.path.join(MEMORY_DIR, filename)
        if not os.path.exists(filepath):
            continue

        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        paragraphs = content.split('\n\n')
        for p in paragraphs:
            chunk = p.strip()
            if len(chunk) <= 50:
                continue
            h = text_hash(chunk)
            if h in existing_hashes:
                continue
            pending.append((h, chunk, filename))
            existing_hashes.add(h)

    # Batch embed to reduce network overhead
    BATCH_SIZE = 16
    ts = now_iso()
    for i in range(0, len(pending), BATCH_SIZE):
        batch = pending[i:i + BATCH_SIZE]
        texts = [item[1] for item in batch]
        embeddings = get_embeddings(texts)

        for (h, chunk, filename), embedding in zip(batch, embeddings):
            index.append({
                'hash': h,
                'text': chunk,
                'embedding': embedding,
                'source': filename,
                'timestamp': ts
            })
            count_chunks += 1

    if pending:
        count_files = len(set(item[2] for item in pending))

    save_index(index)

    meta['indexed_file_count'] = len(current_signatures)
    meta['indexed_items'] = len(index)
    meta['file_signatures'] = current_signatures
    meta['updated_at'] = ts if pending else now_iso()
    save_meta(meta)

    update_last_check('vector_sync')
    update_stat('indexed_items', len(index))
    print(
        f"Indexed {count_files} changed files / {count_chunks} chunks. "
        f"Deleted sources cleaned: {len(deleted_files)}. Total items: {len(index)}"
    )


def _passes_filter(item, source=None, since_days=None):
    if source and item.get('source') != source:
        return False
    if since_days is not None:
        ts = parse_iso(item.get('timestamp', now_iso()))
        age_days = (datetime.now(timezone.utc) - ts).total_seconds() / 86400
        if age_days > since_days:
            return False
    return True


def search_memory(query, top_k=5, source=None, since_days=None):
    index = load_index()
    if not index:
        print("Index not found. Run indexing first.")
        return []

    query_embedding = get_embedding(query)

    filtered_items = []
    results = []
    now = datetime.now(timezone.utc)

    for item in index:
        if not _passes_filter(item, source=source, since_days=since_days):
            continue
        vec = item.get('embedding', [])
        if not vec:
            continue
        filtered_items.append(item)

    if np is not None and filtered_items:
        try:
            matrix = np.array([item['embedding'] for item in filtered_items], dtype=np.float32)
            query_vec = np.array(query_embedding, dtype=np.float32)
            sims = matrix @ query_vec

            for i, item in enumerate(filtered_items):
                sim = float(sims[i])
                ts = parse_iso(item.get('timestamp', now_iso()))
                age_days = (now - ts).total_seconds() / 86400
                recency = max(0.90, 1.0 - min(age_days, 30) / 300)
                score = sim * recency
                results.append((score, sim, recency, item))
        except Exception:
            # Fallback to pure-Python path if numpy shape/dtype mismatches occur.
            for item in filtered_items:
                vec = item.get('embedding', [])
                sim = sum(a * b for a, b in zip(query_embedding, vec))
                ts = parse_iso(item.get('timestamp', now_iso()))
                age_days = (now - ts).total_seconds() / 86400
                recency = max(0.90, 1.0 - min(age_days, 30) / 300)
                score = sim * recency
                results.append((score, sim, recency, item))
    else:
        for item in filtered_items:
            vec = item.get('embedding', [])
            sim = sum(a * b for a, b in zip(query_embedding, vec))
            ts = parse_iso(item.get('timestamp', now_iso()))
            age_days = (now - ts).total_seconds() / 86400
            recency = max(0.90, 1.0 - min(age_days, 30) / 300)
            score = sim * recency
            results.append((score, sim, recency, item))

    results.sort(key=lambda x: x[0], reverse=True)

    deduped = []
    seen = set()
    for score, sim, recency, item in results:
        key = text_hash(item.get('text','')) if item.get('text') else (item.get('hash') or item.get('source',''))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item | {'_score': score, '_sim': sim, '_recency': recency})
        if len(deduped) >= top_k:
            break

    return deduped


def print_results(results, as_json=False):
    if as_json:
        slim = []
        for r in results:
            rr = dict(r)
            rr.pop('embedding', None)
            slim.append(rr)
        print(json.dumps(slim, ensure_ascii=False, indent=2))
        return
    for r in results:
        print(f"[{r.get('source')}] score={r.get('_score', 0):.4f} sim={r.get('_sim',0):.4f} recency={r.get('_recency',0):.3f}")
        print(f"  {r.get('text','')[:140]}...")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        if cmd == 'index':
            force = '--force' in sys.argv[2:]
            index_memory(force)
        elif cmd == 'search' and len(sys.argv) > 2:
            query = sys.argv[2]
            top_k = 5
            source = None
            since_days = None
            as_json = '--json' in sys.argv

            for arg in sys.argv[3:]:
                if arg.startswith('--top='):
                    top_k = int(arg.split('=', 1)[1])
                elif arg.startswith('--source='):
                    source = arg.split('=', 1)[1]
                elif arg.startswith('--since_days='):
                    since_days = int(arg.split('=', 1)[1])

            results = search_memory(query, top_k=top_k, source=source, since_days=since_days)
            print_results(results, as_json=as_json)
        else:
            print("Usage: vector_tool.py index [--force] | search 'query' [--top=N] [--source=file.md] [--since_days=N] [--json]")
    else:
        print("Usage: vector_tool.py index [--force] | search 'query' [--top=N] [--source=file.md] [--since_days=N] [--json]")
