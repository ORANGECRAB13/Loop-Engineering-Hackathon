# GreenLight — Human Steps Guide

This guide lists **only the things a person must do by hand**. Everything else
(writing code, wiring the loop, building the dashboard) is done by the AI agents.
These are the steps the AI **cannot** do for you: installing desktop apps, logging
into accounts, approving cloud access, clicking inside web UIs, taking screenshots,
making go/no-go decisions, and rehearsing the demo.

**How to read this guide**
- Do the steps in order. Each step has: **DO THIS** (exact action) and **DONE WHEN**
  (how you know it worked).
- Commands in boxes are copy-paste. Windows commands use PowerShell.
- A ⏱ marks a step that can be slow or get stuck — start it early.
- 🚨 marks a step that can kill the demo if skipped.

**Two people, split roles** (from the plan):
- **Person A** = the spine: AWS, Pomerium, the loop, the audit tab.
- **Person B** = the flow + the show: Nexla, the dashboard visuals.

---

## Part 0 — Before the hackathon starts (do this the night before)

These are slow, network-dependent, or need approvals. Do NOT leave them for the
5-hour window.

### 0.1 — Install Docker Desktop 🚨 (Person A)
Pomerium runs in Docker. No Docker = no real 403 = no demo.

**DO THIS**
1. Download Docker Desktop for Windows: https://www.docker.com/products/docker-desktop/
2. Run the installer, accept defaults, reboot if asked.
3. **Open the Docker Desktop app and leave it running.** The whale icon in the
   system tray (bottom-right) must be steady, not animating.

**DONE WHEN** this prints a version with no error:
```powershell
docker --version
docker ps          # should print an empty table, not an error
```
If `docker ps` says "cannot connect to the Docker daemon", Docker Desktop is not
running — open the app and wait ~30s.

### 0.2 — Install Python 3.11+ (Person A & B)
**DO THIS** — download from https://www.python.org/downloads/ and during install
**check the box "Add Python to PATH"**.

**DONE WHEN**
```powershell
python --version   # 3.11 or higher
```
> Already done on this machine — the `.venv` folder exists. Skip if `python --version` works.

### 0.3 — Install Git (both)
**DONE WHEN** `git --version` prints a version.

### 0.4 — Install the AWS CLI (Person A)
**DO THIS** — download the MSI from
https://awscli.amazonaws.com/AWSCLIV2.msi and run it (defaults are fine).

**DONE WHEN** `aws --version` prints a version.

### 0.5 — Get AWS credentials into the CLI 🚨 (Person A)
The agents call AWS Bedrock and DynamoDB. Without working credentials, none of
that runs.

**DO THIS**
1. Get an **Access Key ID** and **Secret Access Key** for your AWS account
   (AWS Console → top-right name → *Security credentials* → *Create access key*).
2. Run:
   ```powershell
   aws configure
   ```
   Paste the Access Key ID, the Secret Access Key, set default region to
   **`us-west-2`**, and output format `json`.

**DONE WHEN** this prints your account number (not an error):
```powershell
aws sts get-caller-identity
```

### 0.6 — Turn on Bedrock model access ⏱🚨 (Person A)
AWS **retired** the old "Model access → Modify → tick Claude" page (mid-2025).
Serverless models now auto-enable on first invocation. The one gate that remains
for Anthropic: **first-time accounts must submit a one-time "use case" form**
before any Claude call works. Do it now — it's the single most-missed step.

**DO THIS**
1. Switch the console region (top-right selector) to **US West (Oregon) /
   us-west-2**. Gotcha: on a **Billing** page the region selector is *locked*
   (every region shows a 🔒) because Billing is global. Open a **regional**
   service first — easiest is to paste this straight into the browser:
   `https://us-west-2.console.aws.amazon.com/bedrock/home?region=us-west-2#/modelaccess`
   Confirm the top-right selector now reads **Oregon**.
2. Left menu → **Model catalog** → open any **Anthropic → Claude** model.
3. If a **"Submit use case details for Anthropic"** dialog appears, fill it and
   submit (company/URL can be `N/A - AWS hackathon`, industry Healthcare,
   internal users, one line describing the project). It's **once per account**
   and unlocks the **whole Claude family** — you don't repeat it per model.
   If no dialog appears, access is already on.

**DONE WHEN** this **actually invokes** a model and prints `GREENLIGHT OK`
(listing model IDs is NOT proof of access — invocation is):
```powershell
aws bedrock converse --region us-west-2 --model-id us.anthropic.claude-sonnet-4-6 --messages "[{\"role\":\"user\",\"content\":[{\"text\":\"Reply with exactly: GREENLIGHT OK\"}]}]" --query "output.message.content[0].text" --output text
```

**Verified-working model IDs for this account/region** (already pinned in
`src/bedrock_client.py`):
| Role | Model ID — use exactly, incl. the `us.` prefix |
|------|-----------------------------------------------|
| Reasoning (main) | `us.anthropic.claude-sonnet-4-6` |
| Fast/cheap fallback | `us.anthropic.claude-haiku-4-5-20251001-v1:0` |

Two traps that cost us time: (1) `aws bedrock list-foundation-models` shows short
aliases like `anthropic.claude-sonnet-5` that are **not invocable** on this account
(sonnet-5 needs an AWS Sales contact) — ignore them. (2) You **must** use the
`us.` cross-region **inference-profile** prefix + a **versioned** ID; the bare
`anthropic.claude-...` form throws `ValidationException`.

### 0.7 — Confirm your Nexla account 🚨 (Person B)
Nexla is a sponsor tool with a steep learning curve, and its CTO is a judge.
You must be able to log in **before** the clock starts.

**DO THIS**
1. Log into the sponsor-provided Nexla account in your browser.
2. Confirm you can reach the screen where you **create a new Source / Nexset**.
3. If login fails, message the Nexla sponsor rep **tonight**, not tomorrow.

**DONE WHEN** you are logged in and can see the "create source" area of the UI.

### 0.8 — (Optional) Install mkcert for clean HTTPS certs (Person A)
Pomerium serves HTTPS and wants a certificate. `mkcert` makes a locally-trusted
one so the browser doesn't complain. **This is optional** — the plan's fallback is
plain HTTP / `curl -k`, which produces an equally real 403.

**DO THIS** (only if you want clean HTTPS)
```powershell
winget install FiloSottile.mkcert
mkcert -install
```
Then generate certs into the pomerium folder when the AI asks for them:
```powershell
cd pomerium
mkdir certs
mkcert -cert-file certs/_wildcard.localhost.pem -key-file certs/_wildcard.localhost-key.pem "*.localhost" localhost
```

**DONE WHEN** the two `.pem` files exist in `pomerium/certs/`.

---

## Part 1 — Pre-flight check at the venue (first 10 minutes, H0)

Sit down, both people run their checks. If anything below fails, fix it **now** —
this is exactly what the "Task 0 environment checklist" is for.

**Person A — run all four, expect all to succeed:**
```powershell
docker --version
python --version
aws sts get-caller-identity
aws bedrock list-foundation-models --region us-west-2 --query "modelSummaries[?contains(modelId,'claude')].modelId" --output text
```
If the Bedrock line fails → go back to **0.6** immediately. Do not start building.

**Person B — confirm Nexla:** log in and reach the create-source screen again
(sessions expire overnight).

**DONE WHEN** every check above is green for both people.

> After this point most work is the AI writing code. Your job becomes: **run the
> app on your machine, click inside Nexla, take screenshots, and make decisions.**
> The steps below are your remaining human touchpoints, in the order they come up.

---

## Part 2 — Human touchpoints during the build (H0–H4)

### 2.1 — Keep Docker Desktop open (Person A) 🚨
Throughout the whole event, the Docker Desktop app must stay running. If your
laptop sleeps and the whale icon stops, Pomerium dies. Disable sleep for the day:
**Settings → System → Power → Screen and sleep → set "sleep" to Never** while
plugged in.

### 2.2 — Screenshot: Spike A proof (Person A) 🚨
When the AI finishes Spike A, it will run a script that prints:
```
ALLOW: 200 {...dr-chen...}
DENY : 403
```
plus two log lines.

**DO THIS** — take a screenshot of that terminal output.
**Why:** this is your proof the 403 is real, and your fallback if the live demo
hitches. **DONE WHEN** the screenshot is saved somewhere you can find it fast.

### 2.3 — The Nexla work (Person B) 🚨 — this is your biggest hands-on job
The AI cannot click inside the Nexla web UI. You do this part. The 3 messy source
files already exist in `data/sources/` (`licenses.csv`, `ethics_approval.xml`,
`site_agreement.json`).

**DO THIS in the Nexla UI**
1. **Create a Source** for each of the 3 files — ingest the CSV, the XML, and the
   JSON as separate Nexsets. (Upload the files, or point Nexla at them — whichever
   the UI makes easy today.)
2. **Transform** each into ONE shared, clean schema with these columns:
   `hospital_id, doc_type, doc_id, status, source_format`.
3. **Land the output** where the code can read it — either:
   - a file/S3 location the orchestrator can poll, **or**
   - a webhook.
   Pick whichever the UI lets you set up fastest. Tell Person A / the AI the exact
   location or URL so the loop can read it.
4. **Screenshot the "ugly in → clean out" view** 🚨 — the messy sources on one
   side, the single clean feed on the other. **This screenshot is a demo moment.**
5. **Export the Nexset config** and hand it to the AI to commit (this is your
   fallback proof if the live feed misbehaves).

**DONE WHEN** the clean unified feed is landing at a location the AI knows about,
and you have the ugly-in/clean-out screenshot.

> **If Nexla fights you and time runs low:** tell the AI to build the 20-line
> pandas fallback (`src/fallback_unify.py`). In Q&A you say honestly: *"Nexla
> config is exported; we used the demo fallback." Honest beats broken.* But try
> hard first — the CTO is judging.

### 2.4 — Create the DynamoDB table (Person A)
The AI writes the memory code, but a person runs the one command that creates the
cloud table (or just approves the AI running it).

**DO THIS**
```powershell
aws dynamodb create-table --table-name greenlight-memory --attribute-definitions AttributeName=key,AttributeType=S --key-schema AttributeName=key,KeyType=HASH --billing-mode PAY_PER_REQUEST
```
**DONE WHEN**
```powershell
aws dynamodb describe-table --table-name greenlight-memory --query "Table.TableStatus"
```
prints `"ACTIVE"`.

### 2.5 — Run the app on your machine when asked (both)
The AI will ask you to run things locally (it can propose the commands; you press
enter and watch). Typical ones:
```powershell
# start the mock IdP (JWKS endpoint Pomerium validates every agent JWT against --
# without it every call fails)
uvicorn mocks.mock_idp:app --port 9100

# start the mock hospital API
uvicorn mocks.hospital_api:app --port 9000

# start Pomerium
docker compose -f pomerium/docker-compose.yaml up -d

# start the dashboard server
uvicorn src.serve:app --port 8000
```
**Your job:** run them, and **report back what you actually see** — real output,
real errors. Never say "it worked" if you didn't see it work. If an error appears,
paste the whole error to the AI.

### 2.6 — Open the dashboard in a browser (Person B)
When the dashboard server is up, open it in Chrome (usually
`http://localhost:8000` — the AI will confirm the port). Check the three panes
render and the audit tab shows **real** Pomerium log rows. **DONE WHEN** you can
see the timeline, the memory panel, the counter, and the audit table with real
rows.

---

## Part 3 — The two go/no-go decisions (only a human decides these)

### 3.1 — H2 HARD GATE 🚨 (both, together)
Two hours in, stop and honestly answer: **are both spikes closed?**
- **Spike A** = a real ALLOW (200) and a real DENY (403) through Pomerium, logged.
- **Spike B** = one genuine Nexla feed producing the clean unified output.

**DO THIS — decide out loud:**
- Both closed → keep building the full plan.
- One not closed → **re-architect now**, using the fallbacks written in the plan
  (plain-HTTP Pomerium, or the pandas unify). Do **not** push on hoping it fixes
  itself at hour 4 — that is the failure mode that loses this hackathon.

### 3.2 — H4 DEMO-TRIGGER DECISION (both, together)
One hour before the end, decide **how the on-stage denial is triggered**:
- **Audience-triggered** (someone in the room triggers it) — pick this **only** if
  Spike A closed early with slack and the path is rock-solid.
- **Operator-triggered** (you trigger it) — the safe default; the 403 is exactly
  as real. **When unsure, pick this.**

Also at H4: only chase the optional Akash spike if both spikes closed early and
someone is genuinely idle. Otherwise leave it as one spoken roadmap sentence.

---

## Part 4 — Demo day (the last hour, H4–H5)

### 4.1 — Populate the audit tab with real rows (Person A)
Make sure the audit tab is reading the **real** exported Pomerium access log, and
that the highlighted callback row is the exact denial from the cold open. **Rule:
if it's on screen, it exists in a log.** Never paste a fake row.

### 4.2 — Take every fallback screenshot 🚨 (both)
For **each live element**, capture a screenshot that you can show if the live
version hitches on stage:
- [ ] Spike A ALLOW/DENY terminal output (from 2.2)
- [ ] Nexla ugly-in / clean-out view (from 2.3)
- [ ] The audit tab with the highlighted denial row
- [ ] The dashboard with the counter running
- [ ] The learns-beat memory panel showing a write then a read

### 4.3 — Rehearse at least 3 times, timed to 2:40 (both) 🚨
Use the beat sheet in the design spec (§5). A person has to actually speak it and
time it.

**DO THIS**
1. Run the full demo start to finish while one person holds a stopwatch.
2. Target **2 minutes 40 seconds** (leaves slack in a 3-minute slot).
3. **Let the denial beat breathe** — never rush it. The authority beat is the part
   you compress if you're over time.
4. Repeat at least 3×, until it's smooth without reading.

**DONE WHEN** you've run it clean ≥3 times under 2:40 and you know your lines.

### 4.4 — Final commit and push (Person A)
Ask the AI to make the final commit, then confirm it's pushed:
```powershell
git status      # should be clean
git log -1      # your last commit is there
```

---

## Quick reference — the human-only checklist

Night before:
- [ ] Docker Desktop installed and running (0.1) 🚨
- [ ] Python 3.11+ (0.2)
- [ ] Git (0.3)
- [ ] AWS CLI installed (0.4)
- [ ] AWS credentials configured, `aws sts get-caller-identity` works (0.5) 🚨
- [ ] Bedrock Claude invokes — `converse` prints `GREENLIGHT OK` (0.6) ⏱🚨
- [ ] Nexla login confirmed (0.7) 🚨
- [ ] (Optional) mkcert certs generated (0.8)

At the venue:
- [ ] All pre-flight checks green (Part 1)
- [ ] Laptop sleep disabled, Docker stays up (2.1)
- [ ] Spike A screenshot captured (2.2)
- [ ] Nexla feed built + landed + screenshot (2.3) 🚨
- [ ] DynamoDB table ACTIVE (2.4)
- [ ] Ran local apps and reported real output (2.5)
- [ ] Dashboard opens with real audit rows (2.6)

Decisions:
- [ ] H2 gate decided honestly (3.1) 🚨
- [ ] H4 denial-trigger decided (3.2)

Demo day:
- [ ] Audit tab on real log rows (4.1)
- [ ] All fallback screenshots taken (4.2) 🚨
- [ ] Rehearsed ≥3× under 2:40 (4.3) 🚨
- [ ] Final commit pushed (4.4)
```
