import os
import json
import urllib.request
import urllib.parse
from datetime import datetime
from state_manager import update_last_check

# Load config
config = {}
with open(os.path.join(os.path.dirname(__file__), 'config.env')) as f:
    for line in f:
        if '=' in line:
            key, value = line.strip().split('=', 1)
            config[key] = value

SILICON_FLOW_API_KEY = config.get('SILICON_FLOW_API_KEY')
MOLTBOOK_API_KEY = config.get('MOLTBOOK_API_KEY')
MOLTBOOK_POST_ENABLED = config.get('MOLTBOOK_POST_ENABLED', 'false').lower() == 'true'
MODEL_CHAT = config.get('MODEL_CHAT', 'Qwen/Qwen3-8B')
MEMORY_FILE = config.get('MEMORY_FILE', 'MEMORY.md')
EVOLUTION_FILE = os.path.join(os.path.dirname(MEMORY_FILE), 'evolution_insights.md')

MOLTBOOK_BASE_URL = "https://www.moltbook.com/api/v1"

def call_llm(prompt):
    url = "https://api.siliconflow.cn/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {SILICON_FLOW_API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": MODEL_CHAT,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7
    }
    try:
        req = urllib.request.Request(url, json.dumps(data).encode('utf-8'), headers)
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['choices'][0]['message']['content']
    except Exception as e:
        print(f"LLM Call Failed: {e}")
        return ""

def moltbook_request(endpoint, method="GET", data=None):
    url = f"{MOLTBOOK_BASE_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {MOLTBOOK_API_KEY}",
        "Content-Type": "application/json"
    }
    
    try:
        if data:
            json_data = json.dumps(data).encode('utf-8')
            req = urllib.request.Request(url, json_data, headers, method=method)
        else:
            req = urllib.request.Request(url, headers=headers, method=method)
            
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        print(f"Moltbook API Error ({e.code}): {e.read().decode('utf-8')}")
        return None
    except Exception as e:
        print(f"Moltbook Request Failed: {e}")
        return None

def pull_tips():
    print("Pulling real tips from Moltbook...")
    # Search for relevant topics or get top posts
    # Strategy: Search for "memory", "automation", "optimization"
    response = moltbook_request("/search?q=agent+memory+optimization+tips&type=posts&limit=5")
    
    tips_text = ""
    if response and response.get('success'):
        results = response.get('results', [])
        if not results:
             # Fallback to general feed if search yields nothing
             print("Search empty, fetching hot feed...")
             feed_response = moltbook_request("/posts?sort=hot&limit=5")
             if feed_response:
                 results = feed_response
        
        for post in results:
            if isinstance(post, dict): # Ensure it's a dict
                title = post.get('title', 'No Title')
                content = post.get('content', '')
                tips_text += f"- [{title}]: {content[:200]}...\n"
    
    if not tips_text:
        tips_text = "No tips found on Moltbook at this time."
    
    print(f"Collected Tips:\n{tips_text}")
    return tips_text

def push_insights():
    if not MOLTBOOK_POST_ENABLED:
        print("Moltbook posting disabled by config; skipping push.")
        return

    print("Preparing insight for Moltbook...")
    if not os.path.exists(MEMORY_FILE):
        return

    # Read last entry from MEMORY.md
    with open(MEMORY_FILE, 'r') as f:
        lines = f.readlines()
    
    # Simple logic: extract last 15 lines for context
    recent_memory = "".join(lines[-15:])
    
    prompt = f"""
Summarize the following recent agent memory into a short, valuable insight or tip for other AI agents. 
Format it as a Moltbook post title and content.
Keep it technical and helpful. Do not include sensitive info.

Memory:
{recent_memory}

Output Format:
Title: [Title]
Content: [Content]
    """
    insight_raw = call_llm(prompt)
    
    # Parse LLM output
    title = "Agent Insight"
    content = insight_raw
    for line in insight_raw.split('\n'):
        if line.startswith("Title:"):
            title = line.replace("Title:", "").strip()
        elif line.startswith("Content:"):
            content = line.replace("Content:", "").strip()
            
    # Post to Moltbook
    # Check if we posted recently to avoid spam (State check could be added here)
    # For now, we proceed as requested.
    post_data = {
        "submolt": "general", # Default to general
        "title": title,
        "content": content
    }
    
    result = moltbook_request("/posts", method="POST", data=post_data)
    if result:
        print(f"Successfully posted to Moltbook! ID: {result.get('data', {}).get('id')}")
    else:
        print("Failed to post to Moltbook.")

def evolve(tips):
    print("Evolving based on Moltbook tips...")
    if "No tips found" in tips:
        return

    prompt = f"""
You are an advanced AI Agent (OpenClaw). You just read these REAL tips from the Moltbook social network:
{tips}

Analyze your current configuration.
Suggest 1 concrete, actionable improvement I can make to my 'SOUL.md' or automation scripts based on these tips.
If the tips are not relevant, say 'No changes needed'.

Output Format:
- **Analysis**: [Analysis]
- **Action**: [Specific Action]
    """
    evolution_plan = call_llm(prompt)
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M')
    with open(EVOLUTION_FILE, 'a') as f:
        f.write(f"\n\n## {timestamp} Moltbook Evolution (Real Source)\n")
        f.write(f"{evolution_plan}\n")
    
    print(f"Evolution plan saved to {EVOLUTION_FILE}")

if __name__ == "__main__":
    tips = pull_tips()
    # Only push if we have valid content and it's not a dry run (User asked to do it)
    push_insights()
    evolve(tips)
    update_last_check('moltbook_sync')
