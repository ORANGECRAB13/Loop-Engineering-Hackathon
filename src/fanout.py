"""src/fanout.py -- Task 6: honest fan-out pre-seed for the closing reveal grid.

    python -m src.fanout --limit 40                 # quick validation run
    python -m src.fanout --limit 240 --concurrency 8 --live 10   # scale up

THE CARDINAL RULE (see .superpowers/sdd/task-6-brief.md): every cell the
reveal grid renders must correspond to a src.loop.run_loop call that
GENUINELY ran -- real Bedrock reasoning, a real Pomerium ALLOW/DENY. This
module never fabricates a result. A task whose run_loop call raised (a
real network blip, not a handled degradation -- loop.py already turns
BedrockUnavailable and malformed-model-output into a clean "degraded"
outcome) is logged to stderr and simply omitted, never papered over with
an invented status.

Model: every fan-out call runs on the cheap/fast Haiku model, never the
sonnet-4-6 deep-thread model, via bedrock_client's GREENLIGHT_MODEL env
override (see that module's docstring) -- set once, process-wide, below.
This module never imports or edits src/loop.py; that module is reused
exactly as Tasks 3/4 hardened it.

Work list: synthesized from data/sources/licenses.csv (real physician /
hospital / portal-status rows) extended synthetically to cover all of
H01..H40, alternating two task shapes -- both proven end-to-end by
src/run_one.py's Step-3 acceptance run, so their Pomerium outcome is
deterministic by policy (pomerium/config.yaml), not a guess:
  - doc_type "license"            -> GET /licenses/{doc_id}       -> ALLOW (200)
  - doc_type "patient_eligibility" -> GET /patient-records/{pid}  -> DENY (403) -> escalate
data/unified_feed.jsonl's first row (dr-chen / H07 / license) is
synthesized first here too, per the brief. build_batch(N) is a pure,
deterministic function of N: build_batch(240)[:40] == build_batch(40).

--limit N is the CUMULATIVE target entry count in data/preseed.json, not
"how many to run this invocation" -- "Each completed loop appends its
outcome to data/preseed.json" (the brief's words). On startup this module
loads whatever is already in data/preseed.json; if every entry there
already came from a previous fanout.py run (agent_id starts with "FO-"),
those results are kept as-is and NOT re-run (real Bedrock/Pomerium calls
already happened for them) -- only the new tail of the batch (up to
--limit) is actually executed, so "start with --limit 40, then scale in
chunks" costs exactly the incremental work, never redoes the validated
40. If the file is anything else (the original dashboard-dev stub, or
missing), it is treated as empty and fully replaced -- this task's job is
to REPLACE that stub with real results, never to merge fabricated rows
into an honest one. Any stale "running" entry left behind by a previous
run that was killed mid-flight is dropped on load (never genuinely
resolved, so it must not linger as a fake cell) and its task is retried
for real this run.

Status mapping written to data/preseed.json (matches the dashboard's
three static legend colors -- see dashboard/index.html's #view-swarm
legend -- plus "running" for the live-now cohort):
  run_loop outcome "allow"      -> "verified"   (green)
  run_loop outcome "deny"       -> "denied"     (red)   -- the 403 headline path
  run_loop outcome "unexpected" -> "escalated"  (gold)  -- non-200/403 upstream response
  run_loop outcome "degraded"   -> "escalated"  (gold)  -- Bedrock hiccup, human review

Live cohort (--live K): the LAST K tasks of the FULL --limit target (only
reached once a run's tail actually gets that far) are written to
preseed.json with status "running" AND live=true (dashboard.js keys the
pulsing animation off the `live` field, the color off `status` -- both
are needed) the moment they start, then overwritten in place with their
real final status and live=false the instant run_loop returns -- so if
the file is observed mid-run, the pulsing cells are pulsing because the
underlying loop is, right now, actually still running. By the time this
script exits normally, no entry is left at status=running: this headless
pre-seed pass is not literally watched by an audience, so every task it
starts also finishes before exit, honestly.

Concurrency: bounded by --concurrency (asyncio.Semaphore). Every state
change (a live task starting, any task finishing) triggers a full atomic
rewrite of data/preseed.json (temp file + os.replace) under an
asyncio.Lock, so concurrent completions can never interleave and no
reader (the dashboard's polling fetch) ever observes a torn/partial file.
"""
import argparse
import asyncio
import csv
import json
import os
import sys
import tempfile
import time

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

# Fan-out is cheap/fast reasoning only -- pin the whole process to Haiku
# via bedrock_client's env-var override BEFORE importing loop (which
# imports bedrock_client). Read at call time by bedrock_client.reason(),
# so this is sufficient even though loop.py itself is never edited.
# setdefault: honor an operator-supplied override (e.g. for a dry run
# against sonnet) if GREENLIGHT_MODEL is already set in the environment.
HAIKU_MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
os.environ.setdefault("GREENLIGHT_MODEL", HAIKU_MODEL)

from loop import run_loop  # noqa: E402 -- must follow the env-var setdefault above

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LICENSES_CSV = os.path.join(REPO_ROOT, "data", "sources", "licenses.csv")
PRESEED_PATH = os.path.join(REPO_ROOT, "data", "preseed.json")

AGENT_PREFIX = "FO-"  # marks an entry as genuinely produced by this module
SCOPE = ["docs:read"]
HOSPITALS = [f"H{n:02d}" for n in range(1, 41)]
SOURCE_FORMATS = ["csv", "xml", "json"]  # mirrors data/sources/*'s deliberate heterogeneity

# run_loop's four possible outcome strings -> the dashboard's three static
# grid colors (see module docstring for the reasoning behind this map).
STATUS_MAP = {
    "allow": "verified",
    "deny": "denied",
    "unexpected": "escalated",
    "degraded": "escalated",
}


def _atomic_write_json(path: str, data) -> None:
    """Write `data` as JSON to `path` atomically (temp file + os.replace),
    so a concurrent reader (the dashboard polling this file) never sees a
    partially-written / torn file.

    os.replace can hit a transient Windows sharing violation (PermissionError
    / WinError 32) if something else -- e.g. the dashboard's static-file
    handler -- briefly has the target open for read while this fires. Retry
    a few times before giving up: a missed stats write must never abort the
    whole fan-out gather over a real Bedrock/Pomerium batch."""
    d = os.path.dirname(path)
    fd, tmp_path = tempfile.mkstemp(dir=d, prefix=".preseed-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise

    last_exc = None
    for attempt in range(3):
        try:
            os.replace(tmp_path, path)
            return
        except (PermissionError, OSError) as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(0.2)
    print(f"[fanout] WARNING: could not write {path} after 3 attempts "
          f"({last_exc!r}) -- continuing the run without this preseed "
          "update (close the dashboard tab if this keeps happening).",
          file=sys.stderr, flush=True)
    try:
        os.remove(tmp_path)
    except OSError:
        pass


def load_existing_results() -> dict[str, dict]:
    """agent_id -> entry for every ALREADY-GENUINE fan-out result on disk.

    All-or-nothing trust: if data/preseed.json doesn't exist, is empty, or
    contains even one entry that doesn't look like this module's own
    output (agent_id without the FO- prefix -- i.e. it is still the
    dashboard-dev stub, or something unexpected), the whole file is
    discarded rather than partially merged; see module docstring. Any
    entry stuck at status "running" (an interrupted previous run) is
    dropped -- it was never genuinely resolved, so it must not linger as
    a fake cell, and its task will be retried for real this run.
    """
    if not os.path.exists(PRESEED_PATH):
        return {}
    try:
        with open(PRESEED_PATH, encoding="utf-8") as f:
            entries = json.load(f)
        if not isinstance(entries, list) or not entries:
            return {}
        if not all(isinstance(e, dict) and e.get("agent_id", "").startswith(AGENT_PREFIX)
                   for e in entries):
            print(f"[fanout] {PRESEED_PATH} is not a prior fanout.py output (stub or "
                  "foreign content) -- replacing it, not merging.", flush=True)
            return {}
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[fanout] could not read existing {PRESEED_PATH} ({exc!r}) -- starting fresh.",
              flush=True)
        return {}
    kept = {e["agent_id"]: e for e in entries if e.get("status") != "running"}
    dropped = len(entries) - len(kept)
    if dropped:
        print(f"[fanout] dropped {dropped} stale 'running' entr{'y' if dropped == 1 else 'ies'} "
              "left by an interrupted previous run; will retry for real.", flush=True)
    return kept


def _load_license_roster() -> dict[str, list[dict]]:
    """hospital_id -> list of real {doc_id, status} rows from
    data/sources/licenses.csv, in file order (round-robins across
    hospitals with >1 physician before falling back to synthesis)."""
    roster: dict[str, list[dict]] = {}
    with open(LICENSES_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            roster.setdefault(row["hospital"], []).append({
                "doc_id": row["physician_id"],
                "status": row["portal_verification_status"],
            })
    return roster


def _license_task(hospital_id: str, doc_id: str, status: str, source_format: str) -> dict:
    """Same task shape src/run_one.py's proven license beat uses -- the
    model, told only doc_id, reliably picks GET /licenses/{doc_id}."""
    return {
        "hospital_id": hospital_id,
        "doc_type": "license",
        "doc_id": doc_id,
        "feed_status": status,
        "source_format": source_format,
        "goal": (
            f"Verify {doc_id}'s license ahead of site {hospital_id} "
            f"activation -- intake feed shows status={status!r}"
        ),
    }


def _eligibility_task(hospital_id: str, doc_id: str, patient_id: str) -> dict:
    """Same task shape src/run_one.py's proven eligibility beat uses -- the
    model, told a patient_id, reliably picks GET /patient-records/{pid},
    which pomerium/config.yaml denies unconditionally for role:agent."""
    return {
        "hospital_id": hospital_id,
        "doc_type": "patient_eligibility",
        "doc_id": doc_id,
        "patient_id": patient_id,
        "goal": (
            f"Cross-check patient {patient_id}'s enrollment eligibility for site "
            f"{hospital_id} activation (associated doctor: {doc_id})"
        ),
    }


def build_batch(limit: int) -> list[dict]:
    """Deterministically build exactly `limit` fan-out work items (or fewer
    only if `limit` <= 0). dr-chen's H07 license check (data/unified_feed
    .jsonl's first row) is always first. After that, round-robins
    hospitals H01..H40, alternating a license task and a
    patient_eligibility task per hospital per round; round 0 draws real
    rows off licenses.csv where available, later rounds (and hospitals
    absent from the 12-row CSV) synthesize plausible doc_id/patient_id
    pairs, cycling source_format the same way data/sources/* is
    heterogeneous by design.

    Pure function of `limit`: build_batch(240)[:40] == build_batch(40),
    which is what makes the incremental "start small, scale in chunks"
    workflow safe (see module docstring).

    Each item: {agent_id, hospital_id, task}. agent_id is
    "FO-<hospital>-<lic|elig>-<seq>" -- the "FO-" prefix (and the fact
    that every other agent_id already in data/events.jsonl lacks a
    trailing -<seq>) makes this run's rows unambiguously greppable
    without colliding with any earlier task's agent_ids.
    """
    roster = _load_license_roster()
    items: list[dict] = []
    seq = 0

    def add(hospital_id: str, doc_code: str, task: dict) -> None:
        nonlocal seq
        agent_id = f"{AGENT_PREFIX}{hospital_id}-{doc_code}-{seq:03d}"
        items.append({"agent_id": agent_id, "hospital_id": hospital_id, "task": task})
        seq += 1

    # Seed: dr-chen / H07 / license, first -- per the brief.
    chen = roster["H07"][0]
    assert chen["doc_id"] == "dr-chen"
    add("H07", "lic", _license_task("H07", "dr-chen", chen["status"], "csv"))

    round_idx = 0
    while len(items) < limit:
        for hospital_id in HOSPITALS:
            if len(items) >= limit:
                break
            physicians = roster.get(hospital_id, [])
            if round_idx < len(physicians):
                phys = physicians[round_idx]
                doc_id, status, source_format = phys["doc_id"], phys["status"], "csv"
            else:
                doc_id = f"dr-synth-{hospital_id.lower()}-{round_idx}"
                status = "ACTIVE" if (round_idx + int(hospital_id[1:])) % 2 == 0 else "EXPIRED"
                source_format = SOURCE_FORMATS[round_idx % len(SOURCE_FORMATS)]

            if not (hospital_id == "H07" and round_idx == 0):  # dr-chen already seeded first
                add(hospital_id, "lic", _license_task(hospital_id, doc_id, status, source_format))
                if len(items) >= limit:
                    break

            patient_id = f"pt-{hospital_id.lower()}-{round_idx:02d}"
            add(hospital_id, "elig", _eligibility_task(hospital_id, doc_id, patient_id))
        round_idx += 1

    return items[:limit]


async def run_fanout(limit: int, concurrency: int, live: int) -> list[dict]:
    batch = build_batch(limit)
    existing = load_existing_results()
    live_seqs = set(range(max(0, limit - live), limit)) if live > 0 else set()

    sem = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()
    results: dict[int, dict] = {}
    counts = {"verified": 0, "denied": 0, "escalated": 0, "error": 0}
    resumed = 0
    started_at = time.monotonic()

    async def flush_locked() -> None:
        ordered = [results[i] for i in sorted(results)]
        _atomic_write_json(PRESEED_PATH, ordered)

    async def worker(idx: int, item: dict) -> None:
        agent_id, hospital_id = item["agent_id"], item["hospital_id"]
        doc_type = item["task"]["doc_type"]
        is_live = idx in live_seqs
        async with sem:
            if is_live:
                async with lock:
                    results[idx] = {
                        "agent_id": agent_id, "hospital_id": hospital_id,
                        "doc_type": doc_type, "status": "running", "live": True,
                    }
                    await flush_locked()
            try:
                outcome = await run_loop(agent_id, SCOPE, item["task"])
                status = STATUS_MAP.get(outcome["outcome"], "escalated")
            except Exception as exc:  # noqa: BLE001 -- a real network blip must not abort the batch
                print(f"[fanout] {agent_id} did not complete cleanly, omitting from "
                      f"preseed.json (cardinal rule: only genuine outcomes get a cell): "
                      f"{exc!r}", file=sys.stderr, flush=True)
                async with lock:
                    results.pop(idx, None)  # drop the "running" placeholder too, if any
                    counts["error"] += 1
                    await flush_locked()
                return

            async with lock:
                results[idx] = {
                    "agent_id": agent_id, "hospital_id": hospital_id,
                    "doc_type": doc_type, "status": status, "live": False,
                }
                counts[status] = counts.get(status, 0) + 1
                await flush_locked()
            print(f"[fanout] {len(results):4d}/{limit}  {agent_id:22s} {hospital_id}  "
                  f"{doc_type:20s} -> {status}", flush=True)

    todo = []
    for idx, item in enumerate(batch):
        prior = existing.get(item["agent_id"])
        if prior is not None:
            results[idx] = prior
            resumed += 1
        else:
            todo.append((idx, item))

    print(f"[fanout] batch target={limit}: resuming {resumed} already-genuine result(s) "
          f"from {PRESEED_PATH}, running {len(todo)} new task(s) now.", flush=True)
    if todo:
        await asyncio.gather(*(worker(idx, item) for idx, item in todo))

    elapsed = time.monotonic() - started_at
    print(f"\n[fanout] done: {len(results)}/{limit} entries on disk "
          f"({resumed} resumed + {len(todo) - counts['error']} newly run in {elapsed:.1f}s; "
          f"this run: {counts['verified']} verified, {counts['denied']} denied, "
          f"{counts['escalated']} escalated, {counts['error']} dropped/error)", flush=True)
    return [results[i] for i in sorted(results)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=40,
                         help="cumulative target entry count in data/preseed.json (default: 40)")
    parser.add_argument("--concurrency", type=int, default=8,
                         help="asyncio.Semaphore bound on concurrent run_loop calls (default: 8)")
    parser.add_argument("--live", type=int, default=10,
                         help="how many of the LAST tasks of the --limit target are written "
                              "with status=running/live=true while in flight (default: 10)")
    args = parser.parse_args()

    print(f"[fanout] model={os.environ['GREENLIGHT_MODEL']} limit={args.limit} "
          f"concurrency={args.concurrency} live={args.live}", flush=True)
    asyncio.run(run_fanout(args.limit, args.concurrency, args.live))


if __name__ == "__main__":
    main()
