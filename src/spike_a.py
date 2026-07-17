# src/spike_a.py
#
# Proves Spike A end-to-end: an agent JWT gets a real Pomerium ALLOW (200)
# on /licenses/dr-chen and a real Pomerium DENY (403) on
# /patient-records/pt-001, headless (no browser SSO). Run from repo root.
#
# DEVIATION from the brief's literal Step 4: current Pomerium has no
# `access_log_file` config key (verified empirically -- startup errors
# with "unknown config option"). Structured JSON access-log AND
# authorize-log (policy decision + identity: user/email/allow/deny) lines
# stream to stdout, captured via `docker logs`. This script exports the
# last two "authorize check" lines (one per request, each carrying the
# agent identity and the allow/deny verdict) into
# data/pomerium_access.log, matching the brief's intent -- audit rows
# with identity attached, sourced from Pomerium itself.
import subprocess

import localhost_resolve  # noqa: F401  (DNS shim, see module docstring)
import httpx

POMERIUM_BASE = "https://api.localhost:8443"
TOKEN = open("data/agent_token.txt").read().strip()   # minted per Step 1 mechanism (src/mint_token.py)
H = {"Authorization": f"Bearer {TOKEN}"}

allow = httpx.get(f"{POMERIUM_BASE}/licenses/dr-chen", headers=H, verify=False)
deny = httpx.get(f"{POMERIUM_BASE}/patient-records/pt-001", headers=H, verify=False)
print("ALLOW:", allow.status_code, allow.json())
print("DENY :", deny.status_code)
assert allow.status_code == 200 and deny.status_code == 403

# Export Pomerium's own "authorize check" log lines (real policy decision +
# identity claims) for these two requests into data/pomerium_access.log.
raw = subprocess.run(
    ["docker", "logs", "pomerium-pomerium-1"],
    capture_output=True, text=True, check=True,
).stdout
authorize_lines = [ln for ln in raw.splitlines() if '"message":"authorize check"' in ln]
last_two = authorize_lines[-2:]
with open("data/pomerium_access.log", "w") as f:
    f.write("\n".join(last_two) + "\n")

print(open("data/pomerium_access.log").readlines()[-2:])   # both rows, identity attached
