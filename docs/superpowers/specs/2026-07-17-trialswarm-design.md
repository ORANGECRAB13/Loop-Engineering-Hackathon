# GreenLight — the agent that gets told *no* and handles it gracefully

> **Working title:** GreenLight (it activates clinical-trial sites — it "green-lights" the trial). The name is replaceable; the thesis is not.
> **Event:** Loop Engineering Hackathon (tokens&, San Francisco). ~250 builders, single day, ~5h build, ~3-min demo, technical and sponsor-affiliated judging panel.
> **Team:** 2 people.
> **Design date:** 2026-07-17.
> **Origin:** evolution of `new_idea.txt` via a 5-lens adversarial debate (synthesis accepted by the team).
> **Team risk posture:** we explicitly accept shipping an *unfinished* project in pursuit of a *winning* one. When time-pressed, protect the wow — never the completeness.

---

## 0. Win thesis (the sentence that wins)

Every other team in the room will show an agent that **does** something impressive — plans, acts, delivers. This team shows the one thing nobody else will: **an agent that gets told NO by infrastructure it does not control, and handles it gracefully** — it reaches for a patient record with confidence, is stopped cold by a **real Pomerium 403 originating outside its own code**, observes the denial as *data*, re-plans, and hands a human a specific, named, drafted question. Sixty seconds later, the room realizes the denial they just watched **is already a signed line in a compliance record** — the audit trail fell out of the architecture; nobody built it.

In front of THIS panel — engineers from Cursor/Google/Meta trained to smell fake progress bars and who privately fear rogue agent swarms; the CTOs and founders who built Pomerium, Nexla, and Akash and will probe exactly the claims most teams fake — victory comes from being **the team honest enough NOT to animate 600 boxes**, whose two differentiating claims (compliance-falls-out-of-the-log, authority-shrinks-as-it-spreads) are *demonstrated facts enforced by tools the judges built*, not slide rhetoric.

---

## 1. The problem (stakes in <20 seconds of speech)

A drug works. 40 hospitals want to run the trial. Patients are waiting. It takes **seven months** to start — because of paperwork. Before a single patient enrolls, each hospital hands over ~30 documents (doctor licenses, ethics-board approvals, signed agreements), each kept in different software. One coordinator emails all 40, waits nine days, gets the wrong file, emails again. Multiply by 40. **The science is done; the holdup is PDFs.** Every day cut is up to $8M back to the sponsor and a day earlier for someone who doesn't have many.

### The three walls (you must knock down all three)
1. **The data doesn't speak.** 40 hospitals, 40 systems, none compatible. Building 40 integrations costs more than the coordinator.
2. **No hospital will let an AI in.** That's patient data. You cannot hand a model a login and hope.
3. **The regulator demands a name on every action.** An AI that "just did stuff" is legally radioactive — even when it's right.

Old automation moves files but can't reason. AI reasons but can't be trusted with the keys. Neither alone gets past wall two.

---

## 2. The crown jewel (and the re-centering decision)

**STRATEGIC DECISION (approved 2026-07-17):** the swarm is **not the star** — it is the closing *scale-reveal*. The star is **a single loop that gets stopped by external infrastructure and reacts with grace**, plus **the audit trail that falls out of Pomerium's log**.

Why: "watch it breathe, hundreds of loops" is exactly what a technical panel is trained *not* to believe. Two people in five hours cannot run hundreds of genuine reasoning loops; "600" becomes a CSS animation, and the moment a judge asks "run it twice and diff the traces," the suspicion contaminates *everything* — including the real Pomerium and Nexla work. We hide the scale until the end, and we prove what runs is real with a **live cost / latency / LLM-call counter** and with **spoken honesty** about the pre-seed.

The swarm's two *mechanics* survive, each proven with the minimum viable artifact:
- **Gets smarter as it grows** → shared memory (2 loops, 1 provably ordered write→read).
- **Gets less powerful as it spreads** → shrinking authority (2 agents, 1 real 403).

---

## 3. Architecture — each tool kills exactly one wall

| Wall | Tool | How it kills it (load-bearing, not cosmetic) |
|---|---|---|
| 1 — data doesn't speak | **Nexla** | One genuine Nexset collapses 3–5 deliberately heterogeneous mock sources (CSV license roster, FHIR JSON bundle, XML ethics approval, PDF/email attachment) into one clean feed. *Ugly-in / clean-out* shown on screen. Kills wall 1 without building a single integration. |
| 2 — no AI gets in | **Pomerium** | Headless service-to-service enforcement. Every external call routes through the proxy as a distinct principal carrying a scoped JWT. It can read this doctor's license, **never** a patient record — enforced **outside our code**, checked on **every** action. |
| 3 — a name on every action | **Pomerium (the fourth thing, for free)** | Pomerium's access log — every action, allow or deny, identity attached — **is** the audit trail. We didn't build compliance; it fell out of the architecture. |
| — tireless reasoning | **AWS** | Bedrock (Claude) for reasoning; **DynamoDB** as the shared-memory context engine the "learns" beat *literally runs on*; plain asyncio/Lambda worker pool for real fan-out. Structural, not an inference cameo. |

**No Step Functions / AgentCore** — un-spiked managed-orchestration surface is scope creep in a ~4-effective-hour window.

### Honest framing (non-negotiable in front of the people who built these tools)
- Compliance: say **"an attributable access log for free — a *necessary* layer of a Part 11 trail,"** NOT "we didn't build compliance." (An HTTP access log proves who touched what — not what was concluded, nor who is legally answerable. Nexla's CTO knows the difference.)
- Authority: say **"our code derives the narrowed scope; Pomerium enforces the boundary at a real decision point,"** NOT macaroon-style native attenuation. (Pomerium does policy-based authz over claims; it does not natively attenuate tokens.)

---

## 4. The loop (one function; the swarm is that function fanned out)

```
plan    → the agent decides the next action to close a missing document
act     → EVERY external call routes through the Pomerium proxy as a
          distinct principal carrying a scoped JWT
observe → a 403 is DATA, not a crash. Also observes telemetry (who replied,
          on which channel, how fast) and writes it to shared memory
re-plan → either proceed, or ESCALATE with a specific, named, drafted
          human question (competence, not helplessness)
```

The agent **spawns children** when the real problem is deeper than the plan (one loop per hospital → one per missing document → more as root causes surface). A child **never** receives more scope than its parent — strict subset, enforced by Pomerium.

### The swarm, honestly sized
- **~10 REAL loops** running headless against mocks → they feed the live cost/latency/LLM-call counter (unfakeable proof of genuine reasoning).
- **A larger batch (~300–1200 tasks)** genuinely pre-computed against mocks minutes before the demo — **said out loud**: *"most of these ran headless a minute ago; these are live right now."*
- **On stage (foreground):** exactly 1 deep thread + the 2-agent pair for the learns beat. The camera follows one thread — the legibility the brief rewards.

---

## 5. The demo arc (3 minutes — beat sheet + spoken script)

**Golden rule:** never open on paperwork. Open on the only unfakeable 15 seconds, *before* skepticism can form.

| Time | Beat | Spoken line |
|---|---|---|
| **0:00–0:15** | **Cold open, in medias res.** Black screen, one line. Agent reaches for the record with visible confidence → **REAL Pomerium 403** arrives from outside the agent's body → flash the policy file for 2s (`doctor_license = ALLOW; patient_record = DENY`). | *"Watch an AI try to open a patient's medical record."* |
| **0:15–0:35** | **Expand out.** Compress the stakes (<20s) + one SOC-2 aside for the engineers. | *"It just got told no by infrastructure it doesn't control. Here's why that's the most important thing you'll see today. A drug works, 40 hospitals want it, patients are waiting — and the holdup is seven months of PDFs. Same architecture answers every security questionnaire in this room."* |
| **0:35–1:15** | **One deep thread (deeper-than-plan).** A loop chasing an "expired" license discovers the license is valid — the *verification portal* is stale. It spawns a child to chase the real problem and drafts a surgical question. | *"Dr. Chen's DEA shows EXPIRED in portal X, but the source PDF is valid through 2027 — which system is the system of record?"* |
| **1:15–1:45** | **The re-plan (callback to the cold open).** Back on the denied patient-record reach: the agent observes the 403, re-plans instead of hallucinating around it, and hands a coordinator the drafted question — the graceful NO a lawyer would approve. | — |
| **1:45–2:10** | **The learns beat (the only cut to a second hospital).** A memory chip leaves Hospital-7's loop → lands in the DynamoDB shared-memory panel (*"answers Slack in 4h, email in 9 days"*) → the differently-colored Hospital-23 loop reads it and **visibly cancels** an email draft to open Slack. Loop-23 provably lacked the knowledge before Loop-7 wrote it. | *"The swarm gets smarter as it grows."* |
| **2:10–2:30** | **The authority beat (optional — first to compress).** Parent spawns a child; the child reaches past its provisioned scope → **real Pomerium 403**. | *"A swarm of 600 agents, mathematically bounded blast radius — a child is provisioned a strict subset, and Pomerium enforces it."* |
| **2:30–3:00** | **Pull back and close.** Reveal the swarm + climbing counter (*"1 of 340, live right now"*). Then the **audit tab**: the first highlighted row is *the exact denial from 0:15*, with a name on it. Name Nexla/Pomerium/AWS **once**, here (where architecture = payoff). | *"DENIED patient-record-read \| agent H23-doc4 \| no human \| escalated. Everyone else built an agent that does something cool. We built one a lawyer would approve — and the most impressive thing it does is get told no, and handle it gracefully."* |

**Rehearse to 2:40.** The authority beat is the compressible slack. The denial is the beat that *must breathe* — never rush it.

---

## 6. Build plan — 5 hours, 2 people

### Fixed division of labor
- **Person A — the spine:** Pomerium enforcement + the real loop + DynamoDB shared memory + the audit tab wired to the real log.
- **Person B — the flow + the show:** the Nexla Nexset + the "watch it breathe" visualization.

### Timeline with gates
| Hour | Action |
|---|---|
| **H0–H1** | **Twin spikes in parallel.** **Spike A (Person A):** a headless agent authenticates *through* the Pomerium proxy → real ALLOW and real DENY, logged, **no interactive SSO**. **Spike B (Person B):** one genuine Nexset collapsing ≥3 heterogeneous mock sources into one clean feed. |
| **H2 — HARD GATE** | If Spike A **or** Spike B has not closed, **re-architect NOW**, not at hour 4. The failure mode that loses this hackathon is a pile of half-wired parts where nothing runs end-to-end at minute 0 of the demo. |
| **H2–H4** | Build the MVP in priority order (§7). A wires the whole spine: real loop → 403 → observe → re-plan → named question. B builds the final Nexset + the visualization. |
| **H4 — DECISION** | Enable the audience-triggered denial **only** if Spike A closed early with slack and the path is rock-solid; otherwise ship the operator-triggered fallback (equally real 403). Release the 90-min Akash spike **only** if A and B closed early and someone is idle. |
| **H4–H5** | Populate the audit tab with real exported log rows. Rehearse the demo ≥3×, timed to 2:40. |

---

## 7. Cut line (MVP + drop order)

**MVP — SHIPS NO MATTER WHAT (build order):**
1. **Real headless Pomerium ALLOW + DENY**, service-to-service, no interactive SSO, logged (Spike A). *The whole demo dies without it.*
2. **The graceful denial:** agent reaches for a patient record → real 403 → observes → re-plans → drafts a specific named human question.
3. **Audit tab** populated with **real rows** exported from Pomerium's access log, with the callback row matching the cold-open denial.
4. **One genuine Nexset** collapsing ≥2–3 heterogeneous sources (the CTO is judging — cannot be shallow).
5. **DynamoDB learns beat:** 2 loops, provably ordered write→read, visible on-screen panel.
6. **Cold-open structure** + live cost/latency/LLM-call counter driven by real loops.

**DROPS FIRST (in this order):**
- (a) Audience-triggered denial → operator-triggered fallback (same real 403).
- (b) The deeper-than-plan child-spawn beat (nice depth, not load-bearing to the thesis).
- (c) The authority-attenuation beat (the patient-record denial already carries the bounded-blast-radius thesis).
- (d) The Akash vLLM spike.
- (e) The 4th/5th Nexla source.
- (f) Runtime set-intersection token derivation (static scoped policies suffice).
- (g) Fan-out beyond ~10 real loops.

---

## 8. Sponsor plan

- **Three sponsors, deep — to the depth the judges who built them will probe:** Pomerium (protagonist) + Nexla (genuine Nexset, its own spike) + AWS (Bedrock + DynamoDB + fan-out).
- **The "≥3 sponsors" constraint:** met with the three above, each load-bearing.
- **Akash (founder on the panel):** the only honest path is a vLLM endpoint on Akash serving the swarm's reasoning (genuinely compute-heavy, genuinely cheaper at scale, and it de-risks the "token cost makes hundreds of loops fake" objection). **But** the two longest poles already consume the hours → **verdict: skip as a load-bearing build**, keep one credible roadmap sentence, 90-min spike only if both spikes close early and someone is idle. Akash-as-a-CPU-box-for-glue-code is the most exposed theater possible in front of the one person who knows what Akash is for — never stage it.
- **Zero.xyz: DROPPED.** An onchain audit trail *contradicts* "compliance fell out of Pomerium's log for free," and anchoring PHI-adjacent data to a public chain reads as crypto-washing to the exact compliance-officer persona the pitch courts.
- **Sponsor naming in the demo:** the 3-minute story stays tool-invisible; name all three **once** at the audit-tab callback. In Q&A / one backup slide, explicitly badge each beat to its sponsor doing its actual job (a sponsor-affiliated panel privately scores "did MY tool do real work" — satisfy that in Q&A, not by interrupting the only differentiated 15 seconds you have).

---

## 9. Ranked risks + mitigations

1. **FATAL — Headless Pomerium enforcement is the longest un-spiked pole.** If the service-to-service path needs interactive IdP/SSO or eats 3 hours, the real 403 (the one thing you must never fake in this room) becomes unbuildable and the centerpiece collapses. → *Spike A first, hour 1, hard gate at hour 2; don't design the demo around the live denial until it closes.*
2. **HIGH — Nexla's CTO is a judge and Nexla has the steepest learning curve.** A shallow or mocked flow in front of its author is a demo-ending tell. → *Dedicated Spike B with its own fallback (pre-built Nexset config), owned by Person B.*
3. **HIGH — A live/audience-triggered denial that hitches on stage** converts your one unfakeable moment into your most visible fake, in front of the judge equipped to spot it. → *Gate it behind Spike A closing early; always arm the operator-triggered fallback whose 403 is equally real; decide at hour 4.*
4. **HIGH — Scope creep.** This is a 3-day build compressed into ~4 effective hours. Without a brutal cut line enforced at hour 1, the team ships half-wired parts. → *Declared cut line + fixed division of labor + hour-2 gate.*
5. **MEDIUM — Scale reads as seeded** to a room trained to see through it; 600 painted boxes poison trust in the real work too. → *Hide the swarm until the closing reveal; live climbing counter; speak the pre-seed honesty line out loud.*
6. **MEDIUM — Overclaiming to the tool-builders.** → *Pre-scripted honest framing (§3).*
7. **LOW — The denial lands as the AI FAILING** (weak, asks for help) instead of AWE (a confident agent stopped cold by law it cannot argue with, then producing a surgical named question). → *Reach with confidence; the 403 arrives from outside; the drafted question is hand-authored to read as competence.*
8. **LOW — 3-minute overrun** rushing the denial, the one beat that must breathe. → *Rehearse to 2:40; the authority beat is the slack; exposition <20s.*

---

## 10. Decisions deferred to build time (do not decide now)
- **Hero-denial trigger:** audience vs operator → **decide at H4** based on Spike A slack. Design assuming audience; arm the operator fallback.
- **Akash:** 90-min spike only if A and B close early and someone is idle.
- **Runtime attenuation vs static policies:** ship static; runtime only if Spike A closes by H3 with real slack.
- **Foreground loop count:** ~10 real headless loops (feed the counter + give AWS genuine fan-out load), but foreground only 1 deep thread + the 2-agent pair. AWS's structural role comes from DynamoDB-as-shared-memory, not boxes on screen.

---

## Appendix — live tensions the debate resolved (for reference)
1. **Loop count:** dissolved — separate "loops that run" (10 headless, feeding the counter + AWS load) from "loops on screen" (1 thread + 2-agent pair).
2. **Denial trigger:** gate at H4; ceiling = audience, floor = operator, same real artifact.
3. **Akash:** skip as build; verbal roadmap; spike only with slack.
4. **Sponsor naming:** invisible during the story, once at the callback; badges in Q&A.
5. **Attenuation:** static for the demo; the unfakeable proof ("child reaches past scope → 403 from infrastructure you don't control") is identical either way.
