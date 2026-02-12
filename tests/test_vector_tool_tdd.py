import os
import sys
import json
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

# Import script module directly
SCRIPTS_DIR = '/data/workspace/skills/intelligent-memory/scripts'
sys.path.append(SCRIPTS_DIR)
import vector_tool  # noqa: E402


class TestVectorToolTDD(unittest.TestCase):
    def test_text_hash_stable(self):
        a = vector_tool.text_hash('  hello world  ')
        b = vector_tool.text_hash('hello world')
        self.assertEqual(a, b)

    def test_parse_iso_invalid_fallback(self):
        dt = vector_tool.parse_iso('not-a-time')
        self.assertIsInstance(dt, datetime)
        self.assertIsNotNone(dt.tzinfo)

    def test_passes_filter_by_source(self):
        item = {'source': 'a.md', 'timestamp': datetime.now(timezone.utc).isoformat()}
        self.assertTrue(vector_tool._passes_filter(item, source='a.md'))
        self.assertFalse(vector_tool._passes_filter(item, source='b.md'))

    def test_passes_filter_by_since_days(self):
        old_ts = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
        item = {'source': 'a.md', 'timestamp': old_ts}
        self.assertFalse(vector_tool._passes_filter(item, since_days=3))
        self.assertTrue(vector_tool._passes_filter(item, since_days=30))

    def test_check_need_update_detects_changed_file_signature(self):
        with tempfile.TemporaryDirectory() as td:
            mem_dir = os.path.join(td, 'memory')
            os.makedirs(mem_dir, exist_ok=True)
            f1 = os.path.join(mem_dir, 'a.md')
            with open(f1, 'w', encoding='utf-8') as f:
                f.write('alpha')

            meta_path = os.path.join(mem_dir, 'vector_index.meta.json')
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'indexed_file_count': 1,
                    'indexed_items': 1,
                    'file_signatures': {'a.md': '0:0'},
                    'updated_at': None,
                }, f)

            old_memory_dir = vector_tool.MEMORY_DIR
            old_meta = vector_tool.VECTOR_META
            try:
                vector_tool.MEMORY_DIR = mem_dir
                vector_tool.VECTOR_META = meta_path
                self.assertTrue(vector_tool.check_need_update())
            finally:
                vector_tool.MEMORY_DIR = old_memory_dir
                vector_tool.VECTOR_META = old_meta


if __name__ == '__main__':
    unittest.main()
