"""src/memory.py -- shared cross-hospital memory over DynamoDB.

Table `greenlight-memory` (PK "key", see src/create_table.py). Thin
put/get wrapper: every call also emits a memory_write/memory_read event
(src/events.py) so the dashboard's shared-memory panel can show provable
write(ts1) -> read(ts2) ordering straight from data/events.jsonl -- the
DynamoDB item and the event log always agree, nothing is reshaped between
them.

Values are short strings (a one-clause conclusion, not a document).

Review fix (Finding 2): put_item/get_item are unguarded network calls to a
third-party service, same class of risk Task 4's Bedrock client already
hardened against. The resource/client is built with bounded connect/read
timeouts and bounded adaptive retries (never hang or retry forever), and
both public functions catch ClientError/BotoCoreError so a DynamoDB outage
degrades to a logged "escalate" event instead of an unhandled exception --
write_memory returns False, read_memory returns None, and callers (see
src/run_learns.py) are expected to treat both as "no shared knowledge",
not crash.
"""
import os
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from events import emit

REGION = "us-west-2"
TABLE_NAME = "greenlight-memory"

_BOTO_CONFIG = Config(
    connect_timeout=3,
    read_timeout=5,
    retries={"max_attempts": 3, "mode": "adaptive"},
)

_ddb = boto3.resource("dynamodb", region_name=REGION, config=_BOTO_CONFIG)
_table = _ddb.Table(TABLE_NAME)


def _degraded(agent_id: str, hospital_id: str) -> None:
    emit(agent_id, hospital_id, "escalate", {
        "question": "Shared memory unavailable -- proceeding without cross-hospital knowledge",
        "degraded": True,
    })


def write_memory(key: str, value: str, agent_id: str, hospital_id: str) -> bool:
    try:
        _table.put_item(Item={"key": key, "value": value})
    except (ClientError, BotoCoreError):
        _degraded(agent_id, hospital_id)
        return False
    emit(agent_id, hospital_id, "memory_write", {"key": key, "value": value})
    return True


def read_memory(key: str, agent_id: str, hospital_id: str) -> str | None:
    try:
        resp = _table.get_item(Key={"key": key})
    except (ClientError, BotoCoreError):
        _degraded(agent_id, hospital_id)
        return None
    value = resp.get("Item", {}).get("value")
    emit(agent_id, hospital_id, "memory_read", {"key": key, "value": value})
    return value
