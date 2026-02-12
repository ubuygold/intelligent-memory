import os
import json
import urllib.request
import urllib.parse
from datetime import datetime

# Load config
config = {}
with open(os.path.join(os.path.dirname(__file__), 'config.env')) as f:
    for line in f:
        if '=' in line:
            key, value = line.strip().split('=', 1)
            config[key] = value

API_KEY = config.get('SILICON_FLOW_API_KEY')
MEMORY_DIR = config.get('MEMORY_DIR', 'memory')
MEMORY_FILE = config.get('MEMORY_FILE', 'MEMORY.md')
SOUL_FILE = config.get('SOUL_FILE', 'SOUL.md')

def scan_errors():
    today = datetime.now().strftime('%Y-%m-%d')
    log_file = os.path.join(MEMORY_DIR, f"{today}.md")
    
    if not os.path.exists(log_file):
        return

    with open(log_file, 'r') as f:
        content = f.read()

    errors = []
    lines = content.split('\n')
    for line in lines:
        if "Traceback" in line or "Error:" in line or "error" in line.lower():
            errors.append(line)

    if errors:
        # Update SOUL.md
        with open(SOUL_FILE, 'a') as f:
            f.write(f"\n\n## {today} Lessons from Errors\n")
            f.write(f"- Avoid errors found in {log_file} at {datetime.now().strftime('%H:%M')}\n")
        print(f"Logged {len(errors)} errors to SOUL.md.")

def recognize_patterns():
    # Placeholder: Analyze tasks or frequency
    # Suggest new skills
    pass

def cross_link_memory():
    # Placeholder: Scan MEMORY.md for keywords and add [[links]]
    pass

if __name__ == "__main__":
    scan_errors()
    recognize_patterns()
    cross_link_memory()
