# src/log_export.py
#
# Standalone, long-lived exporter for Pomerium's own "authorize check" audit
# log lines. Run as a separate process alongside the stack:
#
#     python src/log_export.py
#
# It resolves the Pomerium container dynamically (no hardcoded container
# name -- `docker compose ps` names change with the compose project dir),
# tails `docker logs --follow`, filters for authorize-check lines, and
# APPENDS new ones to data/pomerium_access.log. It is append-only and
# dedupes by the line's "request-id" field, so it is safe to leave running
# across many `python src/spike_a.py` invocations (or multiple concurrent
# agents/tasks) without ever losing or duplicating a row.
#
# On start it first catches up on any matching lines already emitted by the
# container (via a plain `docker logs`, no --follow) that are not yet in the
# log file, then switches to `docker logs --follow --since <now>` to stream
# new ones as they happen.
import os
import re
import subprocess
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_PATH = os.path.join(REPO_ROOT, "data", "pomerium_access.log")
COMPOSE_FILE = os.path.join(REPO_ROOT, "pomerium", "docker-compose.yaml")

AUTHORIZE_CHECK_MARKER = '"message":"authorize check"'
REQUEST_ID_RE = re.compile(r'"request-id":"([^"]+)"')


def resolve_container_id() -> str:
    """Resolve the running Pomerium container id dynamically -- never
    hardcode a container name, since `docker compose` derives it from the
    project/dir name and it can differ across checkouts/machines."""
    out = subprocess.run(
        ["docker", "compose", "-f", COMPOSE_FILE, "ps", "-q", "pomerium"],
        capture_output=True, text=True,
    ).stdout.strip()
    if out:
        return out.splitlines()[0].strip()

    out = subprocess.run(
        ["docker", "ps", "--filter", "name=pomerium", "-q"],
        capture_output=True, text=True,
    ).stdout.strip()
    if out:
        return out.splitlines()[0].strip()

    raise RuntimeError(
        "No running Pomerium container found (checked `docker compose ps` "
        "and `docker ps --filter name=pomerium`). Is the stack up "
        "(`docker compose -f pomerium/docker-compose.yaml up -d`)?"
    )


def extract_request_id(line: str) -> str | None:
    m = REQUEST_ID_RE.search(line)
    return m.group(1) if m else None


def load_seen_request_ids() -> set[str]:
    seen = set()
    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, "r") as f:
            for line in f:
                rid = extract_request_id(line)
                if rid:
                    seen.add(rid)
    return seen


def append_lines(lines: list[str], seen: set[str]) -> int:
    """Append new (deduped by request-id) authorize-check lines. Returns the
    count actually written."""
    new_lines = []
    for ln in lines:
        if AUTHORIZE_CHECK_MARKER not in ln:
            continue
        rid = extract_request_id(ln)
        if rid is None or rid in seen:
            continue
        seen.add(rid)
        new_lines.append(ln.rstrip("\n"))
    if new_lines:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a") as f:
            for ln in new_lines:
                f.write(ln + "\n")
    return len(new_lines)


def main() -> None:
    container_id = resolve_container_id()
    print(f"[log_export] following container {container_id}", flush=True)

    seen = load_seen_request_ids()
    print(f"[log_export] {len(seen)} existing request-id(s) in {LOG_PATH}", flush=True)

    # Catch-up pass: everything the container has emitted so far that isn't
    # in the file yet.
    backlog = subprocess.run(
        ["docker", "logs", container_id],
        capture_output=True, text=True, check=True,
    ).stdout
    written = append_lines(backlog.splitlines(), seen)
    print(f"[log_export] catch-up wrote {written} new row(s)", flush=True)

    # Stream new lines from now on.
    since = str(int(time.time()))
    proc = subprocess.Popen(
        ["docker", "logs", "--follow", "--since", since, container_id],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        bufsize=1,
    )
    print("[log_export] streaming new authorize-check rows... (Ctrl+C to stop)", flush=True)
    try:
        for line in proc.stdout:
            written = append_lines([line], seen)
            if written:
                rid = extract_request_id(line)
                print(f"[log_export] appended row request-id={rid}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
