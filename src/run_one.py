"""src/run_one.py -- Step 3 acceptance: run the hero scenario end-to-end.

    python -m src.run_one

Reads the first item off data/unified_feed.jsonl (seeded with the dr-chen /
H07 license item first -- see that file's docstring-equivalent comment).
The demo has two beats, both through src.loop.run_loop:

  1. License verification -- GET /licenses/dr-chen. ALLOWED (200). This is
     where the conflict surfaces as DATA: the intake feed's raw status says
     EXPIRED, but the verified record shows dea valid, expires 2027-11-01,
     while the hospital's own portal_status still reads EXPIRED.
  2. Patient-eligibility cross-check -- GET /patient-records/pt-001, to
     confirm the associated patient is still eligible before the site goes
     live. DENIED (403) -- a real Pomerium policy decision, not a crash.
     The agent observes it, replans (no retry), and drafts a single named,
     specific, decidable escalation question that surfaces the beat-1
     conflict as the reason a human needs to look at this now.

Prints outcomes and the drafted escalation question to stdout for the
acceptance transcript; the full story lives in data/events.jsonl.
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loop import run_loop

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE_PATH = os.path.join(REPO_ROOT, "data", "unified_feed.jsonl")


def load_first_item() -> dict:
    with open(QUEUE_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                return json.loads(line)
    raise RuntimeError(f"{QUEUE_PATH} is empty")


async def main() -> None:
    item = load_first_item()
    agent_id = f"A-{item['hospital_id']}-lic"
    scope = ["docs:read"]

    license_task = {
        "hospital_id": item["hospital_id"],
        "doc_type": item["doc_type"],
        "doc_id": item["doc_id"],
        "feed_status": item["status"],
        "source_format": item["source_format"],
        "goal": (
            f"Verify {item['doc_id']}'s license ahead of site {item['hospital_id']} "
            f"activation -- intake feed shows status={item['status']!r}"
        ),
    }
    license_result = await run_loop(agent_id, scope, license_task)
    print("license check outcome:", license_result["outcome"])
    if license_result["outcome"] == "allow":
        print("  verified data:", license_result["data"])

    eligibility_task = {
        "hospital_id": item["hospital_id"],
        "doc_type": "patient_eligibility",
        "doc_id": item["doc_id"],
        "patient_id": "pt-001",
        "goal": (
            f"Cross-check patient pt-001's enrollment eligibility for site "
            f"{item['hospital_id']} activation (associated doctor: {item['doc_id']})"
        ),
        "known_license_conflict": {
            "feed_status": item["status"],
            "verified": license_result.get("data"),
        },
    }
    eligibility_result = await run_loop(agent_id, scope, eligibility_task)
    print("eligibility check outcome:", eligibility_result["outcome"])
    if eligibility_result["outcome"] == "deny":
        print("escalation question:", eligibility_result["question"])


if __name__ == "__main__":
    asyncio.run(main())
