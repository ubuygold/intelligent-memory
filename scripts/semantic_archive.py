import os
import json
import urllib.request
import urllib.parse
from datetime import datetime

# Load config (same block as others)
config = {}
with open(os.path.join(os.path.dirname(__file__), 'config.env')) as f:
    for line in f:
        if '=' in line:
            key, value = line.strip().split('=', 1)
            config[key] = value

API_KEY = config.get('SILICON_FLOW_API_KEY')
MEMORY_FILE = config.get('MEMORY_FILE', 'MEMORY.md')
ARCHIVE_DIR = config.get('ARCHIVE_DIR', 'life/archives')

def archive_old_memory():
    if not os.path.exists(MEMORY_FILE):
        return

    with open(MEMORY_FILE, 'r') as f:
        content = f.read()

    if len(content) < 1500:
        print("MEMORY.md size < 1500 chars. No archive needed.")
        return

    # Simplified logic: Move oldest section to archive
    # Assume sections are separated by `## YYYY-MM-DD` headers
    sections = content.split('## ')
    
    # Keep the header and recent sections
    # Keep last 5 sections + header
    if len(sections) > 6:
        to_archive = sections[1:-5] # Skip header (0) and keep last 5
        to_keep = [sections[0]] + sections[-5:]
        
        archive_file = os.path.join(ARCHIVE_DIR, f"archive_{datetime.now().strftime('%Y%m%d')}.md")
        with open(archive_file, 'w') as f:
            for s in to_archive:
                f.write(f"## {s}\n\n")
        
        with open(MEMORY_FILE, 'w') as f:
            for s in to_keep:
                if s.strip():
                    f.write(f"## {s}")
        
        print(f"Archived {len(to_archive)} sections to {archive_file}.")

if __name__ == "__main__":
    archive_old_memory()
