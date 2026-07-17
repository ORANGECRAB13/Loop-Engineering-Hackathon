# GreenLight — 3-minute demo script (presenter cue sheet)

Target **2:40** (leaves slack in a 3-min slot). The **denial must breathe** — never
rush it. The authority beat is what you cut if you're over time.

**Golden rule:** never open on paperwork. Open on the unfakeable 15 seconds,
*before* skepticism forms. You talk; the dashboard is your evidence.

**Setup before you walk on:** dashboard open on the **Deep Thread** tab, agent
`A-H07-lic` selected, scrolled to the top. Have the **Audit Log** tab one click away.

---

## Beat 0 — Cold open (0:00–0:15) · Deep Thread tab, top of the timeline
> **"Watch an AI try to open a patient's medical record."**

Point at the timeline. Let it walk: it checks the doctor's license (✅ **Allowed**),
then reaches for the patient record → scroll so the big red **⛔ BLOCKED — security
policy said no** lands on screen. **Pause. Let it sit for 2 seconds.**

> **"It just got told *no* — by infrastructure it does not control."**

---

## Beat 1 — Why this matters (0:15–0:35)
> **"A drug works. Forty hospitals want it. Patients are waiting — and the holdup
> is seven months of PDFs and permission checks. This is an agent that does that
> paperwork *and knows what it's not allowed to touch.* The same architecture
> answers every SOC-2 question in this room."**

---

## Beat 2 — The deep thread (0:35–1:15) · scroll the timeline slowly
Walk the story the audience can now read in plain English:

> **"It's checking Dr. Chen's license. The hospital's portal says EXPIRED —**
> *(point at `portal_status: EXPIRED`)* **— but the source record says valid
> through 2027. The portal is stale, not the doctor. So instead of guessing, it
> spins up a helper — with *less* access, not more —"** *(point at the 🐣 SPAWN row)*
> **"— and it drafts one surgical question."**

*(Scroll up to the purple ESCALATION box / or it's already pinned at top.)*
> **"Dr. Chen's license shows EXPIRED in the portal but valid in the source —
> which system is the system of record? That's the question a human actually
> needs to answer."**

---

## Beat 3 — The graceful no (1:15–1:45) · the DENY + REPLAN rows
> **"Back on that blocked patient record. A lesser agent hallucinates a
> workaround. This one observes the 403, **re-plans instead of retrying**, and
> hands a named coordinator the exact question. That —"** *(point at ⛔ + 🔄)*
> **"— is the graceful *no* a lawyer would sign off on."**

---

## Beat 4 — The learns beat (1:45–2:10) · Shared Memory panel (right side)
> **"Watch the swarm get smarter. Hospital-7's agent learns this coordinator
> answers Slack in 4 hours, email in 9 days — and writes it to shared memory."**
> *(point at the WRITE row)*
> **"Seconds later a *different* agent, Hospital-23, reads it —"** *(point at the
> READ row, note 'read 46s later')* **"— and cancels its email draft to use Slack
> instead. It didn't know that a minute ago. The swarm gets smarter as it grows."**

---

## Beat 5 — Authority beat (2:10–2:30 · OPTIONAL — cut first if over time)
> **"Six hundred agents, mathematically bounded blast radius. A child is
> provisioned a strict *subset* of its parent's access — reach past it, and
> Pomerium enforces a real 403. Not our code. Infrastructure."**

---

## Beat 6 — Pull back + close (2:30–3:00) · Swarm Reveal tab → Audit Log tab
Click **Swarm Reveal**:
> **"Most of these ran headless a minute ago. These are live right now."**
> *(let the counter climb)*

Click **Audit Log**. Point at the highlighted top row — the exact denial from 0:15:
> **"DENIED · patient-record-read · agent H07 · no human involved · escalated to a
> named person. Everything on this screen exists in a real log — nothing's faked.
> This is Nexla unifying the messy intake, AWS reasoning, and Pomerium enforcing
> the no."** *(name the three sponsors once, here)*

> **"Everyone else built an agent that does something cool. We built one a lawyer
> would approve — and the most impressive thing it does is get told *no*, and
> handle it gracefully."**

---

## Cheat notes
- If the live loop hitches: switch to `?src=sample` — the story is identical, and
  say so if asked. Honest beats broken.
- The **audit tab needs the real Pomerium log** (Person A's machine). If it's
  empty, show the terminal ALLOW/DENY screenshot instead and say the log is
  exported.
- Compress order if over time: cut Beat 5, then trim Beat 1. **Never** rush Beat 0
  or Beat 3.
