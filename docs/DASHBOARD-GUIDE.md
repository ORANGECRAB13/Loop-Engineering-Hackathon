# What Am I Looking At? — A Plain-English Guide to the GreenLight Dashboard

*For anyone — no AI or engineering background needed.*

---

## The 30-second version

GreenLight is a team of AI assistants ("agents") doing the paperwork that delays clinical trials — chasing doctor licenses, ethics approvals, and signed agreements across 40 hospitals. The dashboard is the window into that work. It shows three things:

1. **The agents working** — planning, checking documents, asking humans for help.
2. **The agents being told "no"** — when one reaches for something it's not allowed to touch (like a patient record), a security guard called Pomerium blocks it. The agent doesn't crash or sneak around; it stops, rethinks, and asks a human instead.
3. **The receipts** — every single action, allowed or denied, is written into a permanent log with a name attached. That log is the audit trail a regulator would ask for.

Nothing on this screen is decorative. Every number and every row comes from something that actually happened.

---

## How to open it

1. Ask whoever is running the demo to confirm the server is on (or run: `uvicorn src.serve:app --port 8000` from the project folder).
2. Open a web browser and go to: **http://localhost:8000**
3. That's it. The page updates itself every second — no need to refresh.

---

## The main view — three panels

### Left panel: "the deep thread" (one agent's story)
A timeline of one agent's work, newest at the bottom. You'll see entries like:

- **PLAN** — the agent decided what to do next ("check Dr. Chen's license").
- **ACT** — it did the thing, going through the security gate.
- **ALLOW** (green) — the gate said yes; the agent got the document.
- **DENY** (red, flashes) — the gate said NO. Watch what happens next:
- **REPLAN** — the agent accepts the refusal and changes course. No retry, no workaround.
- **ESCALATE** — the agent writes a short, specific question for a human — for example: *"Dr. Chen's portal says her license is EXPIRED, but the license document itself is valid until 2027 — which one should we trust?"* This is the moment to watch. The AI hit a wall and responded like a competent professional: it asked exactly the right person exactly the right question.

### Right panel: shared memory (the team gets smarter)
When one agent learns something useful — say, *"this hospital's coordinator replies on Slack in 4 hours but takes 9 days by email"* — it writes that note here. Seconds later you'll see a **different** agent at a **different** hospital read the note and change its plan (it cancels an email draft and uses Slack instead). One agent's lesson becomes every agent's lesson.

### Bottom strip: the live counters
Running totals of AI calls made, estimated cost, and response speed — computed from the real activity above. If the agents were fake, these numbers wouldn't move. They move.

---

## The Audit tab — "the receipts"

Switch to the **Audit** tab. Every row is one real entry from the security gate's own log — we display it; we don't write it. Each row shows who asked for what, when, and the verdict:

- **ALLOW** (green) — a permitted action, with the agent's name attached.
- **DENY** (red) — a blocked attempt. Note it has a name too: you can point at the exact moment an AI tried to open a patient record and was stopped.
- **SYSTEM** (dim) — the security gate's own internal housekeeping. Shown so nothing is hidden.
- **N/A** (gray) — requests that never got far enough to be judged.

Why this matters: in regulated industries, "an AI did things" is only acceptable if every action is attributable. This tab is that answer — and nobody had to build it. It's a side effect of routing everything through the security gate.

---

## The Swarm view — "watch it breathe"

This is the wide shot: a grid where **each cell is one agent's completed job** at one hospital. Color shows the outcome (document verified, or denied-and-escalated to a human). A few cells pulse — those are agents **running live right now**.

One honest detail, and it's important: most cells were computed **minutes before** the demo (the label says so on screen), and a handful run live. We say this out loud because every cell — pre-computed or live — maps to a real recorded run in the logs. Nothing on this grid is an animation.

---

## Questions you might ask

**"How do I know this isn't staged?"**
Three ways, all visible: (1) the counters climb as agents work — replays don't cost money or take time; (2) run it twice and the AI's wording changes, because it's genuinely thinking, not reading a script; (3) every event on screen has a matching row in a log file you can open.

**"What happens if an AI goes rogue?"**
It structurally can't do much. Each agent carries a badge listing what it may touch. A "child" agent's badge is always a subset of its parent's — and the security gate, not our code, enforces it. You saw the proof already: the red DENY rows.

**"Why is being told 'no' the highlight?"**
Anyone can demo an AI doing something cool. The hard part — the part hospitals and regulators care about — is an AI that hits a boundary and behaves: stops, logs it, asks a human. That's what turns "impressive" into "deployable."
