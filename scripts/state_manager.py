import json
import os
import time
from datetime import datetime

STATE_FILE = '/data/workspace/memory/heartbeat-state.json'

class SystemState:
    # Applying Moltbook Tip: Use __slots__ to reduce memory footprint for long-running agents
    __slots__ = ['last_checks', 'stats', 'file_path']

    def __init__(self, file_path):
        self.file_path = file_path
        self.load()

    def load(self):
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'r') as f:
                    data = json.load(f)
                    self.last_checks = data.get("lastChecks", {})
                    self.stats = data.get("stats", {})
            except Exception:
                self._init_defaults()
        else:
            self._init_defaults()

    def _init_defaults(self):
        self.last_checks = {
            "checkpoint": None,
            "vector_sync": None,
            "moltbook_sync": None,
            "health_check": None
        }
        self.stats = {
            "memory_size": 0,
            "indexed_items": 0,
            "health_score": 0
        }

    def save(self):
        state_data = {
            "lastChecks": self.last_checks,
            "stats": self.stats
        }
        with open(self.file_path, 'w') as f:
            json.dump(state_data, f, indent=2)

# Singleton-like functional wrappers for backward compatibility
_state_instance = SystemState(STATE_FILE)

def load_state():
    _state_instance.load()
    return {"lastChecks": _state_instance.last_checks, "stats": _state_instance.stats}

def update_last_check(check_name):
    _state_instance.load()
    _state_instance.last_checks[check_name] = int(time.time())
    _state_instance.save()

def update_stat(key, value):
    _state_instance.load()
    _state_instance.stats[key] = value
    _state_instance.save()

def get_last_check(check_name):
    _state_instance.load()
    return _state_instance.last_checks.get(check_name)
