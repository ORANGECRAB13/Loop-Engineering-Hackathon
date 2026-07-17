"""src/loop.py -- the one loop function. 403 is data, not a crash.

An agent reaches for a resource through Pomerium's real policy proxy.
- ALLOW (200): emit allow with the response payload.
- DENY (403, a real Pomerium policy decision -- the mock upstream's
  handler for that path is never invoked): emit deny, replan (no retry,
  no workaround), then draft ONE named, specific, decidable escalation
  question for a human coordinator and emit escalate. No hallucination:
  the drafted question only references facts present in `task` / the
  denial itself.

Reused across every queue item -- see src/run_one.py for the Step-3
acceptance demo (two calls: a license verification that surfaces a
feed-vs-source conflict, then a patient-eligibility check that gets a
real 403).
"""
import json
import os
import re
import socket
import sys

import httpx

# src/mint_token.py and src/jwt_keys.py use bare same-directory imports
# (see spike_a.py's docstring); make sure src/ itself is importable
# regardless of whether this module was loaded via `python -m src.x`
# (sys.path[0] = repo root) or a direct script run.
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import localhost_resolve  # noqa: F401  DNS shim for *.localhost (str hosts)
import mint_token

# DEVIATION (found, not in the brief): localhost_resolve's shim compares
# `host` against a str set, which only matches sync httpx/httpcore's
# resolver. httpx.AsyncClient resolves via anyio -> asyncio
# loop.getaddrinfo, which calls socket.getaddrinfo with `host` already
# encoded to *bytes* -- so the sync-only shim silently never pins
# api.localhost for async calls (getaddrinfo failure). Since run_loop is
# required to be async, we extend the same shim here (without touching
# src/localhost_resolve.py, which belongs to another workstream) to also
# match bytes-encoded pinned hosts.
_PINNED_HOSTS = {"api.localhost", "authenticate.localhost"}
_prev_getaddrinfo = socket.getaddrinfo


def _dual_patched_getaddrinfo(host, *args, **kwargs):
    hostname = host.decode() if isinstance(host, bytes) else host
    if hostname in _PINNED_HOSTS:
        host = "127.0.0.1"
    return _prev_getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _dual_patched_getaddrinfo

from bedrock_client import reason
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

Example: "Dr. Chen's DEA shows EXPIRED in the hospital verification portal, but \
the source license PDF is valid through 2027-11-01 -- which system is the \
system of record?"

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


async def run_loop(agent_id: str, scope: list[str], task: dict) -> dict:
    hospital_id = task["hospital_id"]
    goal = task.get("goal") or f"Verify {task.get('doc_type', 'document')} for {hospital_id}"
    emit(agent_id, hospital_id, "plan", {"goal": goal})

    plan = _parse_json_object(reason(OPERATOR_SYSTEM, json.dumps(task)))
    path = plan["path"] if plan["path"].startswith("/") else "/" + plan["path"]

    emit(agent_id, hospital_id, "act", {"action": f"GET {path}", "via": "pomerium"})
    resp = await act_through_pomerium(agent_id, plan)

    if resp.status_code == 403:
        emit(agent_id, hospital_id, "deny", {
            "status": 403, "url": path,
            "reason": "Pomerium policy denied this request (claim/role: agent)",
        })
        emit(agent_id, hospital_id, "replan", {
            "from": path, "to": "escalate to human coordinator",
            "reason": "blocked by Pomerium policy; no retry, no hallucinated workaround",
        })
        question = reason(ESCALATE_SYSTEM, denial_context(task, path, resp.status_code)).strip()
        if len(question) >= 2 and question[0] == '"' and question[-1] == '"':
            question = question[1:-1].strip()
        emit(agent_id, hospital_id, "escalate", {
            "question": question, "recipient": f"coordinator@{hospital_id}",
        })
        return {"outcome": "deny", "question": question}

    try:
        body = resp.json()
    except ValueError:
        body = {}
    payload = {"status": resp.status_code, **body}
    emit(agent_id, hospital_id, "allow", payload)
    return {"outcome": "allow", "data": body}
