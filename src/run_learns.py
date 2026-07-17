"""src/run_learns.py -- the "learns" beat: shared memory across hospitals.

    python -m src.run_learns

Two sequential beats. H07 completes its write before H23 starts (a plain
`await` in sequence, not a race) so the write(ts1) -> read(ts2) ordering
in data/events.jsonl is provably real, not timestamp luck:

  1. H07 (agent A-H07-coord) fetches its own coordinator's RAW contact
     history through Pomerium (GET /coordinator-contact-log/H07, a real
     ALLOW -- see mocks/hospital_api.py). It reasons over that data with
     Bedrock ("which channel should future agents use, and why?") and
     writes the conclusion to shared memory (DynamoDB table
     `greenlight-memory`, via src/memory.py). Nothing about "slack is
     faster" is hardcoded here -- it is derived from the fetched rows.

  2. H23 (agent A-H23-coord), working an unrelated ethics-approval task
     for a different hospital, plans to reach its coordinator by email.
     Before drafting, it reads shared memory for H07's key. Bedrock
     reviews what memory returned and decides whether to cancel the email
     draft; because the fetched evidence is unambiguous (slack ~50x
     faster), it cancels it and switches to slack, emitting
     `replan {"from": "email", "to": "slack", "reason": "shared memory: ..."}`.

Prints the derived channel decision and H23's replan to stdout; the full
ordered story lives in data/events.jsonl.
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loop import act_through_pomerium, _parse_json_object
from bedrock_client import reason
from events import emit
from memory import read_memory, write_memory

MEMORY_KEY = "H07-coordinator-channel"

LEARN_SYSTEM = """You are a credentialing-operations agent reviewing a hospital \
coordinator's raw contact history: a JSON list of \
{"channel", "sent", "replied_after_hours"} rows. Decide which channel future \
agents contacting this SAME coordinator should prefer, based only on this \
evidence.

Respond with ONLY a JSON object, no prose, no markdown fences:
{"channel": "name of the faster channel from the evidence", "summary": \
"one short clause naming both channels' reply times, e.g. 'channel-x: \
median reply Nh; channel-y: median reply Mh' -- substitute the ACTUAL \
channel names and reply-time figures found in the evidence, never these \
placeholders"}
"""

DRAFT_SYSTEM = """You are a credentialing-operations agent about to reach a \
hospital coordinator by email to resolve an outstanding document. Before \
sending, you check shared memory for guidance about this coordinator's \
responsiveness by channel.

If shared_memory is null, keep the plan as email (no guidance to act on).
If shared_memory has guidance recommending a faster channel, cancel the \
email draft and switch to it.

Respond with ONLY a JSON object, no prose, no markdown fences:
{"channel": "email or the recommended channel", "cancel_email": true or \
false, "reason": "one short sentence citing the shared-memory evidence"}
"""


async def h07_learns() -> str | None:
    """H07 fetches its own contact log through Pomerium, reasons over it,
    and writes the conclusion to shared memory. Returns the written value,
    or None if the fetch failed (non-200 or a raised exception) or the
    memory write degraded -- either way the learn phase is skipped
    cleanly rather than raising."""
    agent_id, hospital_id = "A-H07-coord", "H07"
    path = "/coordinator-contact-log/H07"

    emit(agent_id, hospital_id, "plan", {
        "goal": "Review H07 coordinator's raw contact history to determine "
                "which channel future agents should prefer",
    })
    emit(agent_id, hospital_id, "act", {"action": f"GET {path}", "via": "pomerium"})
    try:
        resp = await act_through_pomerium(agent_id, {"path": path})
        resp.raise_for_status()
        contact_log = resp.json()
    except Exception as exc:  # noqa: BLE001 -- any fetch failure degrades, never crashes
        emit(agent_id, hospital_id, "escalate", {
            "question": "Shared memory unavailable -- proceeding without cross-hospital "
                         f"knowledge (coordinator-contact-log fetch failed: {exc!r})",
            "degraded": True,
        })
        return None
    emit(agent_id, hospital_id, "allow", {"status": resp.status_code, "contact_log": contact_log})

    decision = _parse_json_object(reason(LEARN_SYSTEM, json.dumps(contact_log)))
    summary = decision["summary"]
    if not write_memory(MEMORY_KEY, summary, agent_id, hospital_id):
        return None
    return summary


async def h23_replans() -> None:
    """H23 plans an email, reads shared memory first, and cancels the email
    draft in favor of whatever memory recommends."""
    agent_id, hospital_id = "A-H23-coord", "H23"

    emit(agent_id, hospital_id, "plan", {
        "goal": "Reach H23 coordinator to confirm an outstanding ethics-approval document",
    })
    emit(agent_id, hospital_id, "act", {"action": "draft outreach message", "channel": "email"})

    memory_value = read_memory(MEMORY_KEY, agent_id, hospital_id)

    draft = _parse_json_object(reason(DRAFT_SYSTEM, json.dumps({
        "planned_channel": "email",
        "shared_memory": {"key": MEMORY_KEY, "value": memory_value} if memory_value else None,
    })))

    if draft.get("cancel_email") and draft.get("channel") != "email":
        emit(agent_id, hospital_id, "replan", {
            "from": "email", "to": draft["channel"],
            "reason": f"shared memory: {memory_value}",
        })
        emit(agent_id, hospital_id, "act", {"action": "send message", "channel": draft["channel"]})
    else:
        emit(agent_id, hospital_id, "act", {"action": "send message", "channel": "email"})


async def main() -> None:
    summary = await h07_learns()
    if summary is None:
        print("H07 learn phase degraded (contact-log fetch or memory write failed) -- "
              "continuing to H23 against whatever shared memory already holds, if anything.")
    else:
        print("H07 learned and wrote to shared memory:", summary)

    # events.py timestamps are second-resolution (out of this task's file
    # mandate to change). H23 already only starts after H07's write
    # `await`-completes -- this pause just guarantees that causal order is
    # ALSO legible as ts_write < ts_read (not ==) at that resolution,
    # rather than changing when anything actually happens.
    await asyncio.sleep(1.5)

    await h23_replans()
    print("H23 read shared memory before drafting outreach -- see data/events.jsonl "
          "for the full write(ts1) -> read(ts2) -> replan story.")


if __name__ == "__main__":
    # Last-resort guard (Finding 2): whatever goes wrong upstream -- Bedrock,
    # Pomerium, DynamoDB -- must never surface as a raw traceback on a demo
    # screen. Everything with a specific recovery path already degrades
    # cleanly above (see h07_learns, memory.py); this is the backstop for
    # anything unanticipated.
    try:
        asyncio.run(main())
    except Exception as exc:  # noqa: BLE001 -- deliberately broad, see comment above
        print(f"run_learns degraded and stopped early: {exc!r}")
        sys.exit(0)
