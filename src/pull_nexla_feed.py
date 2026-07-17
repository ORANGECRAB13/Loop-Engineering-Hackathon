"""src/pull_nexla_feed.py -- pull the live unified feed from Nexla into the
loop's input file.

    NEXLA_API_KEY=<service-key> python -m src.pull_nexla_feed

Person B's Nexla flow ingests the 3 heterogeneous sources (licenses.csv,
ethics_approval.xml, site_agreement.json) and transforms them into ONE
schema: hospital_id, doc_type, doc_id, status, source_format. Nexla does not
write to our S3 bucket, so we pull the transformed records over the Nexla
REST API (the service key is exchanged for a short-lived session token) and
write them to data/unified_feed.jsonl -- exactly what src/run_one.py reads.

Auth (verified working): POST {BASE}/token with `Authorization: Basic <raw
service-key>` (NOT base64-re-encoded) + Accept vnd.nexla.api.v1+json +
Content-Length: 0 -> {"access_token": ...}. Then Bearer that token.

Sample records come back as {"input": {...}, "output": {"rawMessage": {...5
fields...}}}; we take output.rawMessage (the transformed row).
"""
import json
import os
import sys
from pathlib import Path

import httpx

BASE = "https://dataops.nexla.io/nexla-api"
ACCEPT = "application/vnd.nexla.api.v1+json"
FIELDS = ("hospital_id", "doc_type", "doc_id", "status", "source_format")

# The hero item run_one.py expects on line 1: Dr. Chen's license at site H07,
# where the feed's raw EXPIRED status conflicts with the verified record.
HERO = {"doc_id": "dr-chen", "doc_type": "license"}

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "data" / "unified_feed.jsonl"


def _token(key: str) -> str:
    r = httpx.post(
        f"{BASE}/token",
        headers={"Authorization": f"Basic {key}", "Accept": ACCEPT, "Content-Length": "0"},
        timeout=25,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def _record(item: dict) -> dict | None:
    """Extract the transformed 5-field row from a sample item, or None."""
    rec = (item.get("output") or {}).get("rawMessage") or item.get("rawMessage")
    if isinstance(rec, dict) and all(f in rec for f in FIELDS):
        return {f: rec[f] for f in FIELDS}
    return None


def pull() -> list[dict]:
    key = os.environ.get("NEXLA_API_KEY")
    if not key:
        sys.exit("NEXLA_API_KEY not set in environment.")
    h = {"Authorization": f"Bearer {_token(key)}", "Accept": ACCEPT}

    dsets = httpx.get(f"{BASE}/data_sets", headers=h, timeout=30).json()
    dsets = dsets if isinstance(dsets, list) else dsets.get("items", [])
    unified = [d for d in dsets if isinstance(d, dict) and "unified" in (d.get("name") or "").lower()]
    if not unified:
        sys.exit("No 'Unified' Nexset found via the API -- is the flow active?")

    seen, records = set(), []
    for d in unified:
        did, name = d.get("id"), d.get("name")
        try:
            rows = httpx.get(f"{BASE}/data_sets/{did}/samples", headers=h, timeout=40).json()
        except Exception as exc:  # noqa: BLE001 -- one bad Nexset must not sink the pull
            print(f"  ! {name} ({did}) samples failed: {exc!r}")
            continue
        n_before = len(records)
        for it in rows if isinstance(rows, list) else []:
            rec = _record(it)
            if not rec:
                continue
            dedupe_key = (rec["hospital_id"], rec["doc_type"], rec["doc_id"])
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            records.append(rec)
        print(f"  + {name} ({did}): {len(records) - n_before} new record(s)")

    # Hero first, so run_one.py's load_first_item() picks it up.
    records.sort(key=lambda r: (r["doc_id"] != HERO["doc_id"] or r["doc_type"] != HERO["doc_type"]))
    return records


def main() -> None:
    records = pull()
    if not records:
        sys.exit("Pulled 0 valid records -- nothing written (feed empty or schema mismatch).")

    hero_ok = records[0]["doc_id"] == HERO["doc_id"] and records[0]["doc_type"] == HERO["doc_type"]
    if OUT_PATH.exists():
        OUT_PATH.rename(OUT_PATH.with_suffix(".jsonl.bak"))  # keep the previous feed
    OUT_PATH.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    print(f"\nWrote {len(records)} record(s) to {OUT_PATH.relative_to(REPO_ROOT)}")
    print(f"Hero (dr-chen license) on line 1: {'YES' if hero_ok else 'NO -- run_one will use a different item!'}")
    from collections import Counter
    print("by doc_type:", dict(Counter(r["doc_type"] for r in records)))
    print("by source_format:", dict(Counter(r["source_format"] for r in records)))


if __name__ == "__main__":
    main()
