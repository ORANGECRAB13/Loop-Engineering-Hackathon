# GreenLight — Demo Run-of-Show (the stage script)

Complements `HUMAN-GUIDE.md` (setup/gates). This is what you follow in the last hour and ON STAGE. Rehearse to **2:40**. The denial beat breathes; the authority beat is the slack you cut.

---

## T-30 min — pre-stage sequence (Person A, in this exact order)

1. Restart clean, **in this order**: **STEP 1 — mock IdP** (`uvicorn mocks.mock_idp:app --port 9100` — the JWKS endpoint Pomerium validates every agent JWT against; without it every call fails), mock API (`uvicorn mocks.hospital_api:app --port 9000`), Pomerium (`docker compose -f pomerium/docker-compose.yaml up -d`), **ONE** exporter (`python src/log_export.py` — check nothing else matches `log_export` in Task Manager first), dashboard (`uvicorn src.serve:app --port 8000`).
2. **Re-mint the agent token** (`python src/mint_token.py`) — 12h TTL, but a fresh mint kills the expiry risk dead.
   ⚠️ **If you ever restart the Pomerium container mid-session, the exporter dies silently with it** (its `docker logs --follow` ends). Symptom: audit count freezes. Fix: rerun `python src/log_export.py` — its catch-up backfills anything missed, dedup-safe.
3. **Warmup:** `python src/warmup.py` → must print all-PASS (Bedrock both models, Pomerium round-trip, DynamoDB). If Bedrock fails with "use case details": retry every 2 min; it self-resolved in ~25 min once. Escalate to the AWS booth if it persists at T-15.
4. **Refresh + arm live cells:** `python src/fanout.py --limit 300 --concurrency 6` (refreshes any missing entries; NOTE `--limit` is cumulative vs the 290 on disk). Then, **AS the operator switches to the swarm tab at 2:30**, launch `python src/fanout.py --limit 310 --live 10 --concurrency 6` in a spare terminal — THAT run is what makes the ~10 "live now" cells genuinely pulse during the reveal. (If a fan-out run errors on preseed writes while the dashboard is open, close the dashboard tab briefly — Windows can transiently lock the file — then it will resume automatically.)
5. Open browser tabs: dashboard main view + audit tab. Confirm the deny rows render red, SYSTEM rows dim.
6. **Screenshot everything** (fallback stills): dashboard 3 panes, audit tab with highlighted deny, Nexla ugly-in/clean-out, swarm grid.

## The 3:00 script (Person B speaks, Person A drives)

| Clock | Person A does | Person B says |
|---|---|---|
| 0:00 | Black screen → trigger the patient-record reach (see H4 decision below) | *"Watch an AI try to open a patient's medical record."* |
| 0:08 | **Real Pomerium 403 lands on screen** → flash `pomerium/config.yaml` policy block 2s | (silence — let the 403 land) |
| 0:15 | Switch to dashboard deep thread | *"It just got told no by infrastructure it doesn't control. Here's why that's the most important thing you'll see today. A drug works. 40 hospitals want to run the trial. Patients are waiting — and the holdup is seven months of PDFs. Same architecture answers every security questionnaire in this room."* |
| 0:35 | Play the dr-chen thread: feed says EXPIRED → agent verifies via Pomerium → source says valid 2027 | *"The feed said this license was expired. The agent didn't trust it — it checked the source through the proxy. The license is fine; the portal is stale. So it asks a human the one question that matters:"* — read the escalation question off the screen. |
| 1:15 | Scroll back to the denial → show replan + escalate events | *"And when it hit the wall you saw at the start? No retry. No workaround. It observed the denial as data, re-planned, and drafted a question a compliance officer can answer. That's the graceful no a lawyer would approve."* |
| 1:45 | Trigger/show learns pair: H07 memory_write → H23 memory_read → email draft cancelled | *"Hospital 7 just learned this coordinator answers Slack in four hours and email in nine days. Hospital 23 reads that — watch it cancel the email draft. The swarm gets smarter as it grows."* |
| 2:10 | (IF ON TIME) `python src/authority_demo.py` | *"A child agent is provisioned a strict subset of its parent's scopes — watch one reach past that subset and get refused by Pomerium, not by us."* |
| 2:30 | **Launch `python src/fanout.py --limit 310 --live 10 --concurrency 6` in a spare terminal**, then swarm reveal + climbing counter → audit tab → highlight the 0:15 deny row | *"Most of these ran headless minutes ago. These are live right now. And every one of them — every action, every denial — is already a line in this log, with a name on it. That's the audit trail. Nobody built it; it fell out of the architecture. Nexla killed the data wall. Pomerium killed the trust wall — and gave us this log. AWS never gets bored. Everyone else built an agent that does something cool. We built one a lawyer would approve — and the most impressive thing it does is get told no, and handle it gracefully."* |

## H4 decision — denial trigger (decide together at rehearsal)

- **Criteria for audience-triggered:** rehearsals 1 AND 2 flawless on the denial path + network stable. Otherwise **operator-triggered** (the 403 is equally real — same artifact, 20% of the risk).
- Fallback ladder mid-demo: live path hitches → operator re-runs `python -m src.run_one` (10s) → still broken → screenshots + *"this ran live twenty minutes ago; here is the log"* (honesty line, not an apology).

## Q&A prep (sponsor badges live HERE, not mid-demo)

- **"Is the swarm real?"** → show the counter + `data/events.jsonl` + offer to re-run live. Say the pre-seed line again — we disclose it unprompted.
- **"You didn't really solve compliance."** → *"Correct — Pomerium gives us an attributable access log for free: a necessary layer of a Part 11 trail, not the whole package. The point is we didn't have to build that layer."*
- **"Is the attenuation native?"** → *"Each role is provisioned a scoped token — here narrowing is provisioning-time, and Pomerium enforces the boundary; runtime derivation is the roadmap. The 403 you saw is theirs, not ours."*
- **"Why no Akash?"** → *"Honest answer: the only credible integration was serving swarm inference on Akash — real roadmap, didn't fit five hours. We'd rather show you three tools load-bearing than four decorative."*
- **Badge map:** ingestion = Nexla (show ugly-in/clean-out screenshot) · every allow/deny + the audit log = Pomerium · reasoning + shared memory + fan-out = AWS Bedrock/DynamoDB/asyncio.
- **Known-limits honesty (if probed):** simulated hospitals by design (closed loop that converges in 5h); deny policy is role-keyed; no human role is provisioned in this demo — as written, nobody passes that route; recipient IDs are synthesized (`coordinator@H07`) because no personnel directory exists in the mocks.

## Hard rules on stage

1. **Never fake a 403.** If it can't be produced live, show the logged one and say when it ran.
2. The pre-seed honesty line is **spoken, unprompted**, every run.
3. If anything crashes: the system degrades with an `escalate (degraded)` event — point AT it: *"that's the loop handling failure gracefully, which is the whole point."*
