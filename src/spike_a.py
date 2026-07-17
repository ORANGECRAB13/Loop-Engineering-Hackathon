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
# stream to stdout instead. A separate, long-lived process
# (`python src/log_export.py`) tails `docker logs --follow`, filters for
# "authorize check" lines, and appends them to data/pomerium_access.log
# (append-only, deduped by request-id) -- this script no longer does its
# own export; it only exercises the two requests and, if the exporter has
# already captured rows, prints the latest ones for a quick sanity check.
import localhost_resolve  # noqa: F401  (DNS shim, see module docstring)
import httpx

POMERIUM_BASE = "https://api.localhost:8443"
LOG_PATH = "data/pomerium_access.log"
TOKEN = open("data/agent_token.txt").read().strip()   # minted per Step 1 mechanism (src/mint_token.py)
H = {"Authorization": f"Bearer {TOKEN}"}

allow = httpx.get(f"{POMERIUM_BASE}/licenses/dr-chen", headers=H, verify=False)
deny = httpx.get(f"{POMERIUM_BASE}/patient-records/pt-001", headers=H, verify=False)
print("ALLOW:", allow.status_code, allow.json())
print("DENY :", deny.status_code)
assert allow.status_code == 200 and deny.status_code == 403

# The audit trail (identity + policy verdict for every request) is
# maintained by the independent exporter, not this script. Just show the
# tail of it here as a sanity check.
try:
    with open(LOG_PATH) as f:
        rows = f.readlines()
    if rows:
        print(f"Last rows in {LOG_PATH} ({len(rows)} total):")
        print(rows[-2:])
    else:
        print(
            f"{LOG_PATH} exists but is empty -- is `python src/log_export.py` "
            "running? It streams Pomerium's authorize-check rows into this "
            "file independently of this script."
        )
except FileNotFoundError:
    print(
        f"{LOG_PATH} not found -- start the exporter in another terminal "
        "with `python src/log_export.py` to build the audit trail; "
        "this script's ALLOW/DENY result above is unaffected."
    )
