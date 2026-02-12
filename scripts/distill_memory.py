import os
import json
import urllib.request
import urllib.parse
import time
from datetime import datetime
from state_manager import update_last_check, update_stat
import subprocess

# Load configuration
config = {}
with open(os.path.join(os.path.dirname(__file__), 'config.env')) as f:
    for line in f:
        if '=' in line:
            key, value = line.strip().split('=', 1)
            config[key] = value

API_KEY = config.get('SILICON_FLOW_API_KEY')
MODEL_CHAT = config.get('MODEL_CHAT', 'Qwen/Qwen3-8B')
MEMORY_FILE = config.get('MEMORY_FILE', 'MEMORY.md')
PROPOSALS_FILE = config.get('PROPOSALS_FILE', 'memory/proactive_proposals.md')
MEMORY_DIR = config.get('MEMORY_DIR', 'memory')
LLM_TIMEOUT_SEC = int(config.get('LLM_TIMEOUT_SEC', '25'))
LLM_MAX_RETRIES = int(config.get('LLM_MAX_RETRIES', '3'))
LLM_RETRY_BACKOFF_SEC = float(config.get('LLM_RETRY_BACKOFF_SEC', '1.5'))


def call_llm(prompt, timeout=LLM_TIMEOUT_SEC, max_retries=LLM_MAX_RETRIES):
    url = "https://api.siliconflow.cn/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": MODEL_CHAT,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7
    }

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(url, json.dumps(data).encode('utf-8'), headers)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                result = json.loads(response.read().decode('utf-8'))
                return result['choices'][0]['message']['content']
        except Exception as e:
            last_error = e
            if attempt < max_retries:
                time.sleep(LLM_RETRY_BACKOFF_SEC * attempt)

    raise RuntimeError(f"LLM call failed after {max_retries} attempts: {last_error}")

def check_memory_size():
    """Checks MEMORY.md size and triggers archive if > 1500 chars"""
    if os.path.exists(MEMORY_FILE):
        size = os.path.getsize(MEMORY_FILE)
        update_stat('memory_size', size)
        
        if size > 1500:
            print("MEMORY.md > 1500 chars. Triggering Semantic Archive...")
            subprocess.run(['python3', 'skills/intelligent-memory/scripts/semantic_archive.py'])

def validate_memory_content(body: str) -> bool:
    required_headers = [
        '## 👤 用户偏好与沟通 (User Preferences & Style)',
        '## 🏗️ 系统架构与配置 (Infrastructure & Integrations)',
        '## ⚙️ 自动化工作流 (Automations & Cron)',
        '## 🚩 关键里程碑与决策 (Significant Milestones)',
        '## 💡 主动建议记录 (Proactive Proposals)'
    ]
    forbidden_markers = [
        '## Every Session',
        '## Safety',
        '## Discord 工作流',
        '## Tools',
        'RUNBOOK',
        'AGENTS.md'
    ]

    if any(h not in body for h in required_headers):
        return False
    if any(m in body for m in forbidden_markers):
        return False
    return True


def distill_today_memory():
    log_today = datetime.now().strftime('%Y-%m-%d')
    log_file = os.path.join(MEMORY_DIR, f"{log_today}.md")
    
    if not os.path.exists(log_file):
        print(f"No log found for today ({log_today}).")
        return

    with open(log_file, 'r') as f:
        log_content = f.read()

    # Read existing MEMORY.md
    existing_memory = ""
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, 'r') as f:
            existing_memory = f.read()

    prompt = f"""
You are a high-density memory architect. 
Your goal is to update the existing THEMATIC long-term memory with NEW significant signals from today's log.

### EXISTING THEMATIC MEMORY:
{existing_memory}

### TODAY'S LOG:
{log_content}

### INSTRUCTIONS:
1. DO NOT use dates as headers. Use the existing thematic headers.
2. MERGE new facts into existing bullets if related.
3. REMOVE old, outdated, or redundant information to keep the memory tight.
4. If a new milestone occurred, add it to the "Significant Milestones" section.
5. KEEP the target size under 300 tokens. Every word must count.
6. NO meta-commentary. Return ONLY the full updated Markdown content starting from the first ## section.
7. Do NOT include operational constitutions/workflow rules (those belong to AGENTS.md), and do NOT include runbook procedures.
8. MEMORY.md should store facts/state/preferences only, not instructions on how the agent should behave globally.

### CATEGORIES TO MAINTAIN:
- ## 👤 用户偏好与沟通 (User Preferences & Style)
- ## 🏗️ 系统架构与配置 (Infrastructure & Integrations)
- ## ⚙️ 自动化工作流 (Automations & Cron)
- ## 🚩 关键里程碑与决策 (Significant Milestones)
- ## 💡 主动建议记录 (Proactive Proposals)
    """

    try:
        updated_body = call_llm(prompt)
    except Exception as e:
        print(f"LLM call failed. Keep existing MEMORY.md unchanged. Error: {e}")
        return

    if not updated_body or len(updated_body) < 100:
        print("LLM returned insufficient content. Aborting update.")
        return

    if not validate_memory_content(updated_body):
        print("Validation failed: generated MEMORY content crossed boundaries or missed required thematic headers. Keep existing MEMORY.md unchanged.")
        return

    # Reconstruct full file (atomic write)
    header = "# MEMORY.md\n\nThis file contains the distilled long-term memory of the agent, organized by core themes to ensure permanent signal clarity.\n\n"
    final_content = header + updated_body.strip()
    tmp_file = f"{MEMORY_FILE}.tmp"

    with open(tmp_file, 'w', encoding='utf-8') as f:
        f.write(final_content)
    os.replace(tmp_file, MEMORY_FILE)

    update_last_check('checkpoint')
    print("Thematic memory updated successfully.")
    check_memory_size()

if __name__ == "__main__":
    distill_today_memory()
