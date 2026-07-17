"""src/memory.py -- shared cross-hospital memory over DynamoDB.

Table `greenlight-memory` (PK "key", see src/create_table.py). Thin
put/get wrapper: every call also emits a memory_write/memory_read event
(src/events.py) so the dashboard's shared-memory panel can show provable
write(ts1) -> read(ts2) ordering straight from data/events.jsonl -- the
DynamoDB item and the event log always agree, nothing is reshaped between
them.

Values are short strings (a one-clause conclusion, not a document).
"""
import os
import sys

import boto3

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from events import emit

REGION = "us-west-2"
TABLE_NAME = "greenlight-memory"

_ddb = boto3.resource("dynamodb", region_name=REGION)
_table = _ddb.Table(TABLE_NAME)


def write_memory(key: str, value: str, agent_id: str, hospital_id: str) -> None:
    _table.put_item(Item={"key": key, "value": value})
    emit(agent_id, hospital_id, "memory_write", {"key": key, "value": value})


def read_memory(key: str, agent_id: str, hospital_id: str) -> str | None:
    resp = _table.get_item(Key={"key": key})
    value = resp.get("Item", {}).get("value")
    emit(agent_id, hospital_id, "memory_read", {"key": key, "value": value})
    return value
