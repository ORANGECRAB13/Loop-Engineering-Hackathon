"""src/authority_demo.py -- attenuation beat, made honest.

A child agent is minted with a narrowed scope (no "docs:read") -- a strict
subset of its parent's default claims (see src/mint_token.py's
DEFAULT_CLAIMS). It makes ONE real request through Pomerium for
/licenses/dr-chen and gets refused: pomerium/config.yaml's /licenses route
requires `claim/scope: "docs:read"`, so Pomerium's own policy engine denies
it -- not our application code. This script prints the real 403 and the
matching row from the audit log (data/pomerium_access.log), which is the
same file the dashboard's Audit tab renders.

    python src/authority_demo.py
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import localhost_resolve  # noqa: E402,F401 -- DNS shim for *.localhost
import httpx  # noqa: E402

from mint_token import mint  # noqa: E402

POMERIUM_BASE = "https://api.localhost:8443"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_PATH = os.path.join(REPO_ROOT, "data", "pomerium_access.log")

# A child agent provisioned with NO docs:read scope -- narrower than the
# parent's default (DEFAULT_CLAIMS in mint_token.py carries "docs:read").
CHILD_CLAIMS = {
    "sub": "agent-child-01",
    "email": "agent-child-01@greenlight.local",
    "role": "agent",
    "scope": "",
}


def main() -> None:
    token = mint(CHILD_CLAIMS)
    resp = httpx.get(
        f"{POMERIUM_BASE}/licenses/dr-chen",
        headers={"Authorization": f"Bearer {token}"},
        verify=False, timeout=10.0,
    )
    print(f"child agent (scope={CHILD_CLAIMS['scope']!r}) -> "
          f"GET /licenses/dr-chen -> {resp.status_code}")
    if resp.status_code != 403:
        print(f"UNEXPECTED: expected a real 403, got {resp.status_code}: "
              f"{resp.text[:200]}", file=sys.stderr)
        sys.exit(1)

    time.sleep(1.5)  # let src/log_export.py's tail catch the fresh line
    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, encoding="utf-8") as f:
            rows = [ln.strip() for ln in f if "authorize check" in ln]
        print("matching audit log row:",
              rows[-1] if rows else "(none yet -- is src/log_export.py running?)")
    else:
        print(f"{LOG_PATH} not found -- is src/log_export.py running?")


if __name__ == "__main__":
    main()
