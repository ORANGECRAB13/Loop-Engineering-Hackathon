"""src/warmup.py -- demo-day dependency smoke test.

    python -m src.warmup

Run this immediately before the live demo. It exercises every external
dependency the demo touches -- both Bedrock models, a real Pomerium ALLOW
round-trip, and a DynamoDB read -- and prints one PASS/FAIL line per
dependency. This is the insurance against the account's intermittent
Bedrock "use case details ... not been submitted" gate (see
bedrock_client.py's docstring: Task 3 hit a real ~25-minute outage on
first contact) surfacing live in front of an audience instead of a minute
before doors open.

Deliberately independent of src/loop.py, src/memory.py and src/events.py:
none of those emit real demo events for this warmup traffic (a
"warmup-agent" row would be dishonest clutter in data/events.jsonl, which
is exactly the file the dashboard's live event stream reads verbatim --
see that module's docstring). Every check here is read-only or
side-effect-free from the demo's point of view.

Never raises: every check is caught individually and reported, so one
dependency being down still tells you about the others. Exit code is 0
only if every check passed, 1 otherwise -- suitable for a pre-demo CI-gate
style invocation, not just human reading.
"""
import os
import sys
import time

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import localhost_resolve  # noqa: F401 -- DNS shim for *.localhost, see its own docstring
import boto3
import httpx
from botocore.config import Config

import bedrock_client
import mint_token

POMERIUM_BASE = "https://api.localhost:8443"
HAIKU_MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
DDB_REGION = "us-west-2"
DDB_TABLE = "greenlight-memory"
DDB_KEY = "H07-coordinator-channel"  # written for real by src/run_learns.py's H07 beat


def check_bedrock_sonnet() -> str:
    text = bedrock_client.reason(
        "Reply with exactly one word.", "Say: ready", model=bedrock_client.MODEL,
    )
    return f"{bedrock_client.MODEL} -> {text.strip()[:40]!r}"


def check_bedrock_haiku() -> str:
    text = bedrock_client.reason(
        "Reply with exactly one word.", "Say: ready", model=HAIKU_MODEL,
    )
    return f"{HAIKU_MODEL} -> {text.strip()[:40]!r}"


def check_pomerium_allow() -> str:
    token = mint_token.mint({
        "sub": "warmup-check", "email": "warmup-check@greenlight.local",
        "role": "agent", "scope": "docs:read",
    })
    resp = httpx.get(
        f"{POMERIUM_BASE}/licenses/warmup-check",
        headers={"Authorization": f"Bearer {token}"},
        verify=False, timeout=10.0,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"expected 200 ALLOW, got {resp.status_code}: {resp.text[:200]}")
    return f"200 ALLOW via {POMERIUM_BASE}/licenses/warmup-check"


def check_dynamodb() -> str:
    # Own client/table, independent of src/memory.py's module-level singleton
    # and its emit() side effects (see module docstring).
    config = Config(connect_timeout=3, read_timeout=5, retries={"max_attempts": 3, "mode": "adaptive"})
    table = boto3.resource("dynamodb", region_name=DDB_REGION, config=config).Table(DDB_TABLE)
    resp = table.get_item(Key={"key": DDB_KEY})
    item = resp.get("Item")
    if item is None:
        return f"get_item ok, table reachable ({DDB_KEY!r} not present -- run src/run_learns.py first for demo content)"
    return f"get_item ok -> {DDB_KEY!r}: {item.get('value', '')!r}"


CHECKS = [
    ("Bedrock sonnet-4-6 (deep-thread model)", check_bedrock_sonnet),
    ("Bedrock haiku-4-5 (fan-out model)", check_bedrock_haiku),
    ("Pomerium ALLOW round-trip", check_pomerium_allow),
    ("DynamoDB greenlight-memory get_item", check_dynamodb),
]


def main() -> int:
    print("[warmup] pre-demo dependency check\n")
    all_pass = True
    for name, fn in CHECKS:
        started = time.monotonic()
        try:
            detail = fn()
            elapsed = time.monotonic() - started
            print(f"PASS  {name} ({elapsed:.1f}s)\n      {detail}")
        except Exception as exc:  # noqa: BLE001 -- warmup must never crash, only report
            elapsed = time.monotonic() - started
            all_pass = False
            print(f"FAIL  {name} ({elapsed:.1f}s)\n      {exc!r}")
    print()
    print("ALL PASS -- go." if all_pass else "SOME CHECKS FAILED -- see above before demoing.")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
