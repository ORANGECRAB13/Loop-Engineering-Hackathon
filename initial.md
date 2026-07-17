## ColdStart — the outbound loop that rewrites itself

**What it is:** An autonomous recruiting-outreach engine that treats its own strategy as the thing being optimized. It drafts personalized messages to candidates, reads the replies, and — every batch — rewrites its own strategy document based on what actually worked. Then it runs again, better.

**How the loop works:**
- **Plan** — An *Operator* agent reads a plain-English `strategy.md` and drafts outreach for each candidate.
- **Act** — Messages go out (to a simulated inbox), gated by policy.
- **Observe** — Replies stream back as telemetry: response rate by segment, by angle, by message length.
- **Self-correct** — A *Strategist* agent never sees individual candidates, only the aggregate results. Its sole job is to rewrite `strategy.md`. That rewritten doc is the Operator's input next generation.

**The hidden truth:** Each simulated candidate has a persona with real preferences — "Staff engineer, comfortable in her job, ignores generic praise, responds to a hard technical challenge." The Strategist is never told what those preferences are. It has to infer them from response data alone. So when the reply rate climbs from generation 1 to generation 4, the system genuinely discovered something we never gave it.

**The stack, structurally:**
- **Nexla** — the data bus, both directions: candidate data in, reply telemetry back out. It closes the circuit.
- **AWS Bedrock** — the two-role reasoning loop (Operator drafts, Strategist rewrites).
- **Pomerium** — the autonomy boundary. Drafting is free; sending to an external domain requires policy clearance; flagged contacts are denied with a reason. The agent reads the denial, re-plans, and escalates with a scoped, justified request.

**What you see in the demo:** A response-rate curve rising across generations, `strategy.md` v1 next to v4 with the diff highlighted, and — live — the agent hitting a Pomerium wall, understanding why, and routing around it.

---

## Context

**The event.** Loop Engineering Hackathon, San Francisco, hosted by tokens& — an AI community running ~250-person single-day hackathons in SF nearly every Friday. The brief: build self-directing agent loops that plan, act, observe, and self-correct. Roughly 5 hours of build time, short demos, judged on-site. Sponsors: AWS, Nexla, Pomerium, Akash, Zero.xyz, Fillmore by Metaview. The judging panel is heavily technical and heavily sponsor-affiliated — engineers from Cursor, Google, Meta; Nexla's CTO; Akash's founder; product staff from Metaview and Fillmore. Constraint: use at least three sponsors' infrastructure.

**Our team.** Two people. That constraint drove as much of the design as the theme did.

## How we got here

We started from what the room would look like. At a loop-engineering hackathon, the overwhelming majority of ~250 builders will ship a loop that helps *developers*: a coding agent, a test harness, a pipeline that heals itself, an observability layer. All good. All competing with each other for the same slice of attention, in front of judges who have seen those demos dozens of times.

That pointed to the contrarian slot: **every sponsor here is positioned as developer infrastructure, and every demo will reinforce that.** Nexla is "the data layer for AI engineers." Pomerium is "secure your agentic runtime." Useful — and narratively boxed in. Nobody is going to show these tools sitting underneath something a *customer* touches, generating revenue. That's a bigger story for the sponsors than another dev-tool demo, and it's a story only one team in the room gets to tell.

So we picked a commercial workflow — and specifically recruiting outreach, which is Fillmore's exact thesis ("outbound recruiting that runs itself"), with two judges from that world on the panel.

The problem with that choice is that AI outbound is the most saturated category alive. So it can't be the point. The point had to be the loop, which is why the artifact that evolves is a human-readable strategy document rather than a hidden weight vector — the judges can *see* the learning — and why the candidate personas function as a reward signal the system is never handed. That's the difference between a demo that performs learning and one that does it.

**Two people, five hours** forced the rest. The response simulator means no email infrastructure, no deliverability, no domain warmup, no waiting on real humans to reply — a closed loop we fully control, which is the only way this converges inside the time budget. Pomerium's denial is the same economy of design: instead of building a separate governance feature, the block becomes an input to the loop we already have. And we build the whole thing against mocked integrations first, then swap in real ones one at a time — a working loop over one real integration beats a broken loop over three.