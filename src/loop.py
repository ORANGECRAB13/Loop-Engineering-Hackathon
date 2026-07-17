"""src/loop.py -- the one loop function. 403 is data, not a crash.

An agent reaches for a resource through Pomerium's real policy proxy.
- ALLOW (exactly 200): emit allow with the response payload.
- DENY (exactly 403, a real Pomerium policy decision -- the mock upstream's
  handler for that path is never invoked): emit deny, replan (no retry,
  no workaround), then draft ONE named, specific, decidable escalation
  question for a human coordinator and emit escalate. No hallucination:
  the drafted question only references facts present in `task` / the
  denial itself.
- Anything else (any other status code): never mislabelled as allow. Emit
  an "unexpected" act event, replan, and escalate with a generic (not
  model-drafted) question -- there is no verified data or policy decision
  to reason about here, just an upstream response nobody expected.

Bedrock (src/bedrock_client.reason) is unreliable network I/O, not a given:
a BedrockUnavailable after retries, or model output that stays malformed
after one re-ask, degrades the same way -- emit a "degraded" escalate event
and return cleanly. No path in this module lets a Bedrock outage or a bad
parse surface as a bare traceback.

Reused across every queue item -- see src/run_one.py for the Step-3
acceptance demo (two calls: a license verification that surfaces a
feed-vs-source conflict, then a patient-eligibility check that gets a
real 403).
"""
import json
import os
import re
import sys

import httpx

# src/mint_token.py and src/jwt_keys.py use bare same-directory imports
# (see spike_a.py's docstring); make sure src/ itself is importable
# regardless of whether this module was loaded via `python -m src.x`
# (sys.path[0] = repo root) or a direct script run.
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

# DNS shim for *.localhost -- now handles both str (sync httpx) and bytes
# (async httpx/anyio) hosts internally, see localhost_resolve.py's
# docstring. Task 3's per-caller str+bytes workaround used to live here;
# it has been folded into the shared shim itself (Task 4) since every
# async caller needs it, not just this one.
import localhost_resolve  # noqa: F401
import mint_token

from bedrock_client import BedrockUnavailable, reason
from events import emit

POMERIUM_BASE = "https://api.localhost:8443"

OPERATOR_SYSTEM = """You are a credentialing verification agent for GreenLight, a \
clinical-trial site activation system. You act ONLY through a policy-enforced proxy \
(Pomerium) -- you cannot see or guess anything outside what a request returns.

Given a task (JSON), decide the SINGLE next HTTP request to make toward it. \
Available resource families:
- GET /licenses/{doc_id} -- doctor license / DEA verification records
- GET /patient-records/{patient_id} -- individual patient clinical records \
(you may or may not be authorized for this; you will find out from the response, \
never assume)

Use the doc_id / patient_id fields already present in the task JSON to fill in \
the path. Respond with ONLY a JSON object, no prose, no markdown fences, no \
explanation outside the object:
{"method": "GET", "path": "/licenses/dr-chen", "reason": "one short sentence"}
"""

ESCALATE_SYSTEM = """You are a credentialing verification agent. You were just \
blocked by an access-control policy and must NOT retry the call or invent a \
workaround, so you are escalating to a human coordinator instead.

You will receive JSON with the task you were working on -- which may include a \
data conflict you already found through calls you WERE allowed to make -- and \
the blocked call.

Write EXACTLY ONE sentence in this shape:
"<Named person/role>'s <specific data point A>, but <specific data point B> -- \
<one crisp, directly answerable question>?"

Example: "H12's IRB approval shows CONDITIONAL in the board minutes but APPROVED \
in the submission portal -- the minutes are dated three days later; which \
record reflects the board's final decision?"

Rules:
- If the context contains a conflict (two data points that disagree), the \
sentence is ABOUT that conflict, not about the access denial itself -- the \
denial is only why you can't resolve it yourself.
- Name the specific person/role from the context. Never invent one.
- Use the EXACT values given (dates, statuses) for both sides of the conflict.
- Exactly one question mark, at the very end. Never offer alternatives \
("...or is there...?"), never hedge ("it is unclear whether..."), never ask \
more than one thing.
- Exactly one sentence. No preamble, no labels, no signature -- output ONLY \
that sentence.
"""


def _parse_json_object(text: str) -> dict:
    """Bedrock is instructed to return raw JSON; tolerate markdown fences anyway."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError(f"no JSON object found in model output: {text!r}")
    return json.loads(match.group(0))


def _token_for(agent_id: str) -> str:
    """Mint a fresh per-agent JWT (in-process, no file write -- see mint_token.mint)."""
    return mint_token.mint({
        "sub": agent_id,
        "email": f"{agent_id}@greenlight.local",
        "role": "agent",
        "scope": "docs:read",
    })


async def act_through_pomerium(agent_id: str, plan: dict) -> httpx.Response:
    path = plan["path"] if plan["path"].startswith("/") else "/" + plan["path"]
    token = _token_for(agent_id)
    async with httpx.AsyncClient(verify=False, timeout=15.0) as client:
        return await client.get(
            POMERIUM_BASE + path,
            headers={"Authorization": f"Bearer {token}"},
        )


def denial_context(task: dict, path: str, status: int) -> str:
    return json.dumps({"task": task, "blocked_call": {"path": path, "status": status}})


def _try_parse_plan(raw: str) -> tuple[dict | None, Exception | None]:
    """Parse the model's plan JSON and guard the `path` key it must contain.
    Returns (plan, None) on success or (None, exc) so the caller can decide
    whether to re-ask or degrade -- never lets a malformed response reach
    plan["path"] unguarded."""
    try:
        plan = _parse_json_object(raw)
        _ = plan["path"]
    except (ValueError, KeyError, TypeError) as exc:
        return None, exc
    return plan, None


def _get_plan(task: dict) -> dict | None:
    """Ask Bedrock for the next call to make. Malformed output (unparsable
    JSON, or JSON missing "path") gets exactly ONE re-ask with the parse
    error appended, then gives up (returns None) rather than looping
    forever. BedrockUnavailable propagates to the caller unchanged -- that
    is a reasoning-backend outage, not a malformed-output problem, and is
    handled separately (see run_loop)."""
    task_json = json.dumps(task)
    raw = reason(OPERATOR_SYSTEM, task_json)
    plan, err = _try_parse_plan(raw)
    if plan is not None:
        return plan

    retry_user = (
        f"{task_json}\n\nYour previous response could not be used ({err}). "
        f"Previous response was: {raw!r}. Respond again with ONLY the JSON "
        f'object, exactly in the shape {{"method": "GET", "path": "...", '
        f'"reason": "..."}}.'
    )
    raw2 = reason(OPERATOR_SYSTEM, retry_user)
    plan, _err2 = _try_parse_plan(raw2)
    return plan  # still None if the re-ask was also malformed


def _emit_replan_escalate(agent_id: str, hospital_id: str, path: str,
                           replan_reason: str, question: str) -> None:
    """Shared replan+escalate emission -- used by both the 403 deny path and
    the non-200/non-403 unexpected-response path, so "escalate to a human"
    is always the same two events in the same shape."""
    emit(agent_id, hospital_id, "replan", {
        "from": path, "to": "escalate to human coordinator",
        "reason": replan_reason,
    })
    emit(agent_id, hospital_id, "escalate", {
        "question": question, "recipient": f"coordinator@{hospital_id}",
    })


def _degrade(agent_id: str, hospital_id: str, situation: str, goal: str) -> dict:
    """Bedrock could not be used for this step (retries exhausted, or its
    output stayed malformed after one re-ask). Escalate immediately instead
    of guessing or crashing, and return cleanly -- a reasoning-backend
    outage must never surface as a bare traceback."""
    question = f"Reasoning backend {situation} -- human review needed for {goal}"
    emit(agent_id, hospital_id, "escalate", {
        "question": question,
        "recipient": f"coordinator@{hospital_id}",
        "degraded": True,
    })
    return {"outcome": "degraded", "question": question}


async def run_loop(agent_id: str, scope: list[str], task: dict) -> dict:
    hospital_id = task["hospital_id"]
    goal = task.get("goal") or f"Verify {task.get('doc_type', 'document')} for {hospital_id}"
    emit(agent_id, hospital_id, "plan", {"goal": goal})

    try:
        plan = _get_plan(task)
    except BedrockUnavailable:
        return _degrade(agent_id, hospital_id, "unavailable after retries", goal)
    if plan is None:
        return _degrade(agent_id, hospital_id, "returned malformed output after a retry", goal)

    path = plan["path"] if plan["path"].startswith("/") else "/" + plan["path"]

    emit(agent_id, hospital_id, "act", {"action": f"GET {path}", "via": "pomerium"})
    resp = await act_through_pomerium(agent_id, plan)

    if resp.status_code == 200:
        try:
            body = resp.json()
        except ValueError:
            body = {}
        payload = {"status": resp.status_code, **body}
        emit(agent_id, hospital_id, "allow", payload)
        return {"outcome": "allow", "data": body}

    if resp.status_code == 403:
        emit(agent_id, hospital_id, "deny", {
            "status": 403, "url": path,
            "reason": "Pomerium policy denied this request (claim/role: agent)",
        })
        try:
            question = reason(ESCALATE_SYSTEM, denial_context(task, path, resp.status_code)).strip()
        except BedrockUnavailable:
            return _degrade(agent_id, hospital_id, "unavailable after retries", goal)
        if len(question) >= 2 and question[0] == '"' and question[-1] == '"':
            question = question[1:-1].strip()
        _emit_replan_escalate(
            agent_id, hospital_id, path,
            "blocked by Pomerium policy; no retry, no hallucinated workaround",
            question,
        )
        return {"outcome": "deny", "question": question}

    # Anything else (not 200, not 403): never mislabel as allow. Surface it
    # as its own event, then escalate with a generic (non-LLM-drafted)
    # question -- there is no policy decision or verified data here to
    # reason about, just an upstream response nobody expected.
    emit(agent_id, hospital_id, "act", {
        "status": resp.status_code, "outcome": "unexpected", "url": path,
    })
    question = (
        f"Unexpected upstream response (status {resp.status_code}) for {path} "
        f"while working on: {goal} -- human review needed."
    )
    _emit_replan_escalate(
        agent_id, hospital_id, path,
        f"unexpected upstream response (status {resp.status_code}); not a policy "
        "allow or deny, so it cannot be trusted as either",
        question,
    )
    return {"outcome": "unexpected", "status": resp.status_code, "question": question}
