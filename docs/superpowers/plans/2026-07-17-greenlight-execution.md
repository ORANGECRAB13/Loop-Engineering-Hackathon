# GreenLight — 5-Hour Execution Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline execution — team decision: serialized AI workflow, one context line). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the graceful-denial demo (real Pomerium 403 → observe → re-plan → named human question → audit-tab callback) with a genuine Nexla feed and AWS-structural reasoning, inside a 5-hour hackathon window.

**Architecture:** One Python loop function (plan → act-through-Pomerium → observe-403-as-data → re-plan/escalate), fanned out ~10× headless. Pomerium (Docker, local) enforces per-principal scoped access to mock hospital services; its access log feeds the audit tab. Nexla collapses heterogeneous mock sources into the candidate-document feed. Bedrock reasons; DynamoDB is the shared memory.

**Tech Stack:** Python 3.11+ (asyncio, httpx, FastAPI for mocks), Docker (Pomerium), AWS (Bedrock Claude, DynamoDB), Nexla SaaS, single HTML/JS dashboard (no framework).

**Clock authority:** The spec's cut line (§7) overrides task completion. At any gate, protect the wow, not completeness. MVP order: (1) Pomerium ALLOW+DENY → (2) graceful denial → (3) audit tab → (4) Nexset → (5) learns beat → (6) cold open + counter.

## Global Constraints

- All docs, code comments, commit messages: **English**.
- Every external call from an agent goes **through the Pomerium proxy** — no direct hits to mock services from loop code.
- **Never fake a 403.** Every denial shown on screen must exist as a real row in Pomerium's access log.
- Honest framing lines (spec §3) go verbatim into the demo script — do not "improve" them into overclaims.
- No Step Functions / AgentCore / any un-spiked managed service.
- HARD GATE at H2: if Spike A or B is not closed, stop and re-architect (fallbacks inline below).

---

## Task 0: Environment checklist (H0, ≤10 min, both people)

**Files:** Create: `README.md` (one paragraph + how to run), `.gitignore`, `requirements.txt`

- [ ] **Step 1: Verify prerequisites — run each, note failures immediately**

```powershell
docker --version          # need Docker running for Pomerium
python --version          # 3.11+
aws sts get-caller-identity   # AWS creds present
aws bedrock list-foundation-models --region us-west-2 --query "modelSummaries[?contains(modelId,'claude')].modelId" --output text
```
Expected: all succeed. If Bedrock list fails → fix creds/region NOW, not at H3. Nexla: Person B logs into the sponsor-provided Nexla account NOW and confirms access.

- [ ] **Step 2: Scaffold**

```powershell
mkdir src, mocks, pomerium, dashboard, data
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install httpx fastapi uvicorn boto3 pyjwt
pip freeze > requirements.txt
```

- [ ] **Step 3: Commit** — `git add -A; git commit -m "chore: scaffold + env check"`

---

## Task 1: SPIKE A — Pomerium headless ALLOW + DENY (H0–H2, Person A + AI. THE demo dies without this.)

**Files:**
- Create: `mocks/hospital_api.py` (one FastAPI app serving both `/licenses/{id}` and `/patient-records/{id}`)
- Create: `pomerium/config.yaml`, `pomerium/docker-compose.yaml`
- Create: `src/spike_a.py` (client proving ALLOW + DENY through the proxy)

**Interfaces (later tasks rely on these):**
- Produces: `POMERIUM_BASE = "https://localhost:8443"`; agents call `GET {POMERIUM_BASE}/licenses/{doctor_id}` (ALLOW for scoped principal) and `GET {POMERIUM_BASE}/patient-records/{id}` (DENY → real 403). Auth via `Authorization: Bearer <per-agent JWT>` (mechanism pinned in Step 1). Access log lines land in `data/pomerium_access.log` (JSON lines).

- [ ] **Step 1: Pin the headless auth mechanism against CURRENT Pomerium docs (≤20 min, timeboxed)**

Search Pomerium docs for: "service account" headless token, and "JWT" criteria in Pomerium Policy Language (PPL). Primary path: **Pomerium service-account token** passed as `Authorization: Pomerium <token>` (or `Bearer`), subject to PPL policy per route. Fallback path (if service accounts are Enterprise-gated in the current release): mint our own JWTs (`pyjwt`, shared secret/JWKS served from a tiny endpoint), and write PPL `claim/scope` criteria per route. **Either way the DENY must be produced by Pomerium policy, not our code.** Decide in ≤20 min; do not gold-plate.

- [ ] **Step 2: Mock hospital API**

```python
# mocks/hospital_api.py
from fastapi import FastAPI

app = FastAPI()

LICENSES = {"dr-chen": {"id": "dr-chen", "dea": "valid", "expires": "2027-11-01",
                        "portal_status": "EXPIRED"}}  # portal is stale on purpose (deeper-than-plan beat)

@app.get("/licenses/{doc_id}")
def license(doc_id: str):
    return LICENSES.get(doc_id, {"id": doc_id, "dea": "valid", "expires": "2027-01-01",
                                 "portal_status": "ok"})

@app.get("/patient-records/{rec_id}")
def record(rec_id: str):
    # If this handler EVER runs for an agent principal, Pomerium enforcement failed.
    return {"rec_id": rec_id, "phi": "SHOULD NEVER BE REACHED BY AGENTS"}
```
Run: `uvicorn mocks.hospital_api:app --port 9000` → `curl localhost:9000/licenses/dr-chen` returns JSON.

- [ ] **Step 3: Pomerium config — two routes, one scoped principal, explicit deny**

```yaml
# pomerium/config.yaml  (adjust auth stanza to the mechanism pinned in Step 1)
address: :8443
autocert: false
certificate_file: /pomerium/_wildcard.localhost.pem   # mkcert, or self-signed; curl -k is fine
certificate_key_file: /pomerium/_wildcard.localhost-key.pem
authenticate_service_url: https://authenticate.localhost:8443
access_log_file: /pomerium/log/access.log          # ← the audit tab reads THIS
routes:
  - from: https://api.localhost:8443
    to: http://host.docker.internal:9000
    prefix: /licenses
    policy:
      - allow:
          or:
            - claim/scope: "docs:read"             # agent JWTs carry scope claims
  - from: https://api.localhost:8443
    to: http://host.docker.internal:9000
    prefix: /patient-records
    policy:
      - deny:
          or:
            - claim/role: "agent"                  # agents structurally denied
```

```yaml
# pomerium/docker-compose.yaml
services:
  pomerium:
    image: pomerium/pomerium:latest
    ports: ["8443:8443"]
    volumes:
      - ./config.yaml:/pomerium/config.yaml
      - ./certs:/pomerium
      - ../data:/pomerium/log
```
Run: `docker compose -f pomerium/docker-compose.yaml up -d` → container healthy, no config errors in `docker logs`.

- [ ] **Step 4: Prove ALLOW and DENY through the proxy**

```python
# src/spike_a.py
import httpx, json

POMERIUM_BASE = "https://api.localhost:8443"
TOKEN = open("data/agent_token.txt").read().strip()   # minted per Step 1 mechanism
H = {"Authorization": f"Bearer {TOKEN}"}

allow = httpx.get(f"{POMERIUM_BASE}/licenses/dr-chen", headers=H, verify=False)
deny  = httpx.get(f"{POMERIUM_BASE}/patient-records/pt-001", headers=H, verify=False)
print("ALLOW:", allow.status_code, allow.json())
print("DENY :", deny.status_code)
assert allow.status_code == 200 and deny.status_code == 403
print(open("data/pomerium_access.log").readlines()[-2:])   # both rows, identity attached
```
Run: `python src/spike_a.py`
Expected: `ALLOW: 200 {...dr-chen...}` / `DENY : 403` / two JSON log lines with the agent principal. **This output closes Spike A. Screenshot it.**

- [ ] **Step 5: Commit** — `git add -A; git commit -m "feat: spike A closed - real Pomerium ALLOW+DENY, headless, logged"`

**H2 GATE — if not closed:** drop TLS niceties (plain HTTP mode), drop per-scope claims (route-level allow-all vs deny-all for the agent principal is still a real Pomerium 403). If Pomerium itself won't run headless at all: STOP, re-architect the centerpiece with the team before H2:30.

---

## Task 2: SPIKE B — Nexla Nexset (H0–H2, Person B, parallel with Task 1)

**Files:** Create: `data/sources/licenses.csv`, `data/sources/ethics_approval.xml`, `data/sources/site_agreement.json` (FHIR-flavored), `data/sources/coordinator_email.txt`

**Interfaces:** Produces: one Nexla output feed (webhook or file the orchestrator polls) with unified schema `{hospital_id, doc_type, doc_id, status, source_format}` — the loop's work queue.

- [ ] **Step 1: Author 3 deliberately heterogeneous mock sources** (CSV license roster; XML ethics approval; JSON site agreement). 10 rows each, 40 hospital IDs `H01..H40` sprinkled across.
- [ ] **Step 2: In Nexla UI: ingest all 3 as Nexsets, transform to the unified schema, land the output** where the orchestrator can read it (S3 file or webhook — whichever the UI makes easy TODAY).
- [ ] **Step 3: Screenshot ugly-in/clean-out** — this screen IS the wall-1 demo moment.
- [ ] **Step 4: Commit sources + export of the Nexset config** — `git add -A; git commit -m "feat: spike B closed - Nexla feed live"`

**H2 GATE — if not closed:** fallback = keep the 3 ugly sources on screen, write `src/fallback_unify.py` (20 lines of pandas) and say in Q&A "Nexla config exported, demo fallback used" — honest beats broken. But try hard: the CTO is judging.

---

## Task 3: The loop + graceful denial (H2–H3:30, Person A + AI — the centerpiece)

**Files:**
- Create: `src/loop.py` (the one loop function), `src/bedrock_client.py`, `src/events.py` (append-only JSONL event stream the dashboard tails)

**Interfaces:**
- Consumes: Task 1's `POMERIUM_BASE` + per-agent JWT; Task 2's work queue.
- Produces: `data/events.jsonl` — every event `{ts, agent_id, hospital_id, type, payload}` with `type ∈ {plan, act, allow, deny, replan, escalate, memory_write, memory_read, spawn}`. The dashboard renders ONLY from this stream + the Pomerium log. Function: `async def run_loop(agent_id: str, scope: list[str], task: dict) -> None`.

- [ ] **Step 1: Bedrock client (minimal)**

```python
# src/bedrock_client.py
import boto3, json
_rt = boto3.client("bedrock-runtime", region_name="us-west-2")
MODEL = "anthropic.claude-sonnet-5"   # confirm exact id from Task 0 output

def reason(system: str, user: str) -> str:
    r = _rt.converse(modelId=MODEL, system=[{"text": system}],
                     messages=[{"role": "user", "content": [{"text": user}]}])
    return r["output"]["message"]["content"][0]["text"]
```

- [ ] **Step 2: The loop — 403 is data**

```python
# src/loop.py (core shape; keep under ~120 lines)
async def run_loop(agent_id, scope, task):
    emit(agent_id, task["hospital_id"], "plan", {"goal": task["doc_type"]})
    plan = reason(OPERATOR_SYSTEM, json.dumps(task))          # decide next call
    resp = await act_through_pomerium(agent_id, plan)          # httpx via proxy
    if resp.status_code == 403:
        emit(agent_id, task["hospital_id"], "deny", {"url": plan_url(plan)})
        question = reason(ESCALATE_SYSTEM, denial_context(task, resp))
        emit(agent_id, task["hospital_id"], "escalate", {"question": question})
        return                                                  # graceful. no retry, no hallucination
    emit(agent_id, task["hospital_id"], "allow", {"status": resp.status_code})
    # observe: license says valid but portal says EXPIRED → spawn child (stretch beat)
```
ESCALATE_SYSTEM must demand: a named recipient, the specific conflict, one concrete question. Hand-tune until the drafted question reads as competence (spec risk #7).

- [ ] **Step 3: Run ONE loop end-to-end** — `python -m src.run_one` → events.jsonl shows plan→act→deny→escalate, and the deny row exists in `data/pomerium_access.log`. **This is the demo's spine working.**
- [ ] **Step 4: Commit** — `git commit -m "feat: graceful denial loop - real 403 observed, replan, named escalation"`

---

## Task 4: DynamoDB shared memory + learns beat (H3–H3:45, Person A + AI)

**Files:** Create: `src/memory.py`

**Interfaces:** Produces: `write_memory(key, value, agent_id)` / `read_memory(key, agent_id)` over table `greenlight-memory` (PK `key`); both emit `memory_write`/`memory_read` events with timestamps proving order.

- [ ] **Step 1:** `aws dynamodb create-table --table-name greenlight-memory --attribute-definitions AttributeName=key,AttributeType=S --key-schema AttributeName=key,KeyType=HASH --billing-mode PAY_PER_REQUEST`
- [ ] **Step 2:** `src/memory.py` (~25 lines, boto3 put/get + emit). Wire into the loop: after a mock reply arrives fast on "slack", agent H07 writes `{"H07-coordinator": "slack 4h, email 9d"}`; agent H23's plan step reads it and emits `memory_read` + cancels its email draft (emit `replan` with `{"from": "email", "to": "slack"}`).
- [ ] **Step 3:** Run the 2-loop pair → events.jsonl shows write(ts₁) → read(ts₂), ts₁ < ts₂. Commit.

---

## Task 5: Dashboard — audit tab + counter + one deep thread (H3–H4:30, Person B after Spike B)

**Files:** Create: `dashboard/index.html` (single file, vanilla JS, polls `data/events.jsonl` + `data/pomerium_access.log` via a 10-line FastAPI static+tail endpoint in `src/serve.py`)

**Interfaces:** Consumes: Task 3's event stream verbatim — no new data invented in the UI. **Rule: if it's on screen, it exists in a log.**

- [ ] **Step 1:** Three panes: (left) one deep thread — agent events rendered as a vertical timeline; (right) shared-memory panel showing DynamoDB writes/reads landing; (bottom) live counter: `LLM calls / $ est. / p50 latency` computed from events.
- [ ] **Step 2:** AUDIT TAB: table rendered from real `pomerium_access.log` rows (principal, path, allow/deny, ts). A "highlight" button that scrolls to the cold-open denial row. No fabricated rows — ever.
- [ ] **Step 3:** Swarm reveal view: grid of ~340 cells colored by pre-seeded batch results + the ~10 live ones pulsing. Label: `"pre-computed minutes ago" / "live now"` — the honesty is IN the UI.
- [ ] **Step 4:** Commit.

---

## Task 6: Pre-seed, fan-out, rehearsal (H4–H5, both)

- [ ] **Step 1:** `src/fanout.py` — asyncio.gather over ~10 `run_loop` instances against the Nexla work queue; then a ~300-task batch run headless, results into `data/preseed.json` for the reveal grid.
- [ ] **Step 2:** H4 DECISION (spec §10): audience-triggered denial ONLY if Spike A closed early and the path is bulletproof; else operator-triggered (same real 403).
- [ ] **Step 3:** Rehearse ≥3× to 2:40 against the beat sheet (spec §5). The denial breathes; the authority beat is the slack. Screenshot fallbacks for every live element.
- [ ] **Step 4:** Final commit + push.

---

## Self-review notes
- Spec coverage: walls 1–3 → Tasks 2/1/5(audit); crown jewel → Task 3; learns → Task 4; counter+reveal+honesty → Tasks 5/6; cut line + gates embedded at H2/H4. Authority-attenuation beat (spec §5, optional) intentionally has no task — it is drop (c) and only gets built inside Task 6 slack, reusing Task 1's mechanism with a second, narrower-scoped token.
- Pomerium PPL stanzas are the best-known shape as of writing; Task 1 Step 1 exists precisely because the exact auth mechanism MUST be pinned against live docs before trusting this YAML. That uncertainty is the plan's biggest known unknown — which is why it is the first 20 minutes.
- Type consistency: `events.jsonl` schema defined once (Task 3) and consumed read-only (Task 5). `POMERIUM_BASE` defined in Task 1, reused in Task 3.
