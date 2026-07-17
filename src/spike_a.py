# src/spike_a.py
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
print(open("data/pomerium_access.log").readlines()[-2:])   # both rows, identity attached
