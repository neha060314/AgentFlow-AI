import json
import os
from datetime import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(_HERE, "..", "logs", "audit_trail.json")

def _load() -> list:
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE) as f:
            return json.load(f)
    return []

def _save(entries: list):
    os.makedirs("logs", exist_ok=True)
    with open(LOG_FILE, "w") as f:
        json.dump(entries, f, indent=2)

def log(agent: str, action: str, status: str, detail: str = "", reason: str = ""):
    entries = _load()
    entry = {
        "timestamp": datetime.now().isoformat(),
        "agent": agent,
        "action": action,
        "status": status,
        "detail": detail,
        "reason": reason,
    }
    entries.append(entry)
    _save(entries)
    return entry

def get_all() -> list:
    return _load()

def clear():
    _save([])
