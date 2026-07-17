"""src/events.py
Append-only JSONL event stream the dashboard tails (data/events.jsonl).
One JSON object per line: {ts, agent_id, hospital_id, type, payload}.
Nothing here reshapes or buffers -- every emit() call appends one row
immediately, so the file on disk is always the true, current story.
"""
import json
import os
from datetime import datetime, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENTS_PATH = os.path.join(REPO_ROOT, "data", "events.jsonl")

VALID_TYPES = {
    "plan", "act", "allow", "deny", "replan", "escalate",
    "memory_write", "memory_read", "spawn",
}


def emit(agent_id: str, hospital_id: str, type_: str, payload: dict) -> dict:
    if type_ not in VALID_TYPES:
        raise ValueError(f"invalid event type {type_!r}; must be one of {sorted(VALID_TYPES)}")
    row = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "agent_id": agent_id,
        "hospital_id": hospital_id,
        "type": type_,
        "payload": payload,
    }
    os.makedirs(os.path.dirname(EVENTS_PATH), exist_ok=True)
    with open(EVENTS_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    return row
