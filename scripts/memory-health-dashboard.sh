#!/bin/bash

MEMORY_DIR="/data/workspace/memory"
MEMORY_FILE="/data/workspace/MEMORY.md"
VECTOR_INDEX="/data/workspace/memory/vector_index.json"
STATE_FILE="/data/workspace/memory/heartbeat-state.json"

echo "Checking Memory System Health..."

# Directory Check
if [ -d "$MEMORY_DIR" ]; then
    echo "Memory Directory: OK"
else
    echo "Memory Directory: MISSING"
    exit 1
fi

# File Check
if [ -f "$MEMORY_FILE" ]; then
    echo "Memory File: OK"
    SIZE=$(wc -c < "$MEMORY_FILE")
    echo "Memory Size: $SIZE bytes"
else
    echo "Memory File: MISSING"
    exit 1
fi

# Index Check
if [ -f "$VECTOR_INDEX" ]; then
    echo "Vector Index: OK"
else
    echo "Vector Index: MISSING"
fi

# State Check
if [ -f "$STATE_FILE" ]; then
    echo "State File: OK"
    # Call python to read json and update health score
    cd "$(dirname "$0")" && python3 -c "from state_manager import update_stat; update_stat('health_score', 100)"
else
    echo "State File: MISSING (Will be created)"
fi

echo "Health Check Complete."
cd "$(dirname "$0")" && python3 -c "from state_manager import update_last_check; update_last_check('health_check')"
