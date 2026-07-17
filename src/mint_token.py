"""Mint a per-agent JWT (RS256) presented as `Authorization: Bearer <token>`.

This is the headless auth mechanism pinned in Step 1: Pomerium Service
Accounts are Enterprise/Zero-only, so the agent instead carries a
self-minted OIDC-shaped identity token. Pomerium verifies its signature
against the mock IdP's JWKS (mocks/mock_idp.py) and evaluates PPL
`claim/...` criteria against its claims -- the same code path Pomerium
uses for real IdP identity tokens (bearer_token_format: idp_identity_token).

Usage: python src/mint_token.py [claims.json overrides]
Writes: data/agent_token.txt
"""
import sys
import time
import json
import os
from datetime import datetime, timezone

import jwt

from jwt_keys import get_or_create_private_key, private_key_pem, KID

ISSUER = "http://host.docker.internal:9100"
AUDIENCE = "greenlight-agents"  # must match idp_client_id in pomerium/config.yaml

DEFAULT_CLAIMS = {
    "iss": ISSUER,
    "aud": AUDIENCE,
    "sub": "agent-scribe-01",
    "email": "agent-scribe-01@greenlight.local",
    "role": "agent",
    "scope": "docs:read",
}


def mint(claims_override: dict | None = None) -> str:
    key = get_or_create_private_key()
    now = int(time.time())
    claims = dict(DEFAULT_CLAIMS)
    if claims_override:
        claims.update(claims_override)
    # 12h TTL for demo-day convenience -- re-mint immediately before the live demo
    claims.update({"iat": now, "exp": now + 12 * 3600, "nbf": now - 5})
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": KID})
    return token


if __name__ == "__main__":
    override = json.loads(sys.argv[1]) if len(sys.argv) > 1 else None
    token = mint(override)
    out_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "agent_token.txt"), "w") as f:
        f.write(token)
    print("Minted token written to data/agent_token.txt")
    print(token)
    exp = datetime.fromtimestamp(int(time.time()) + 12 * 3600, tz=timezone.utc)
    print(f"Expires: {exp.isoformat()} (12h TTL -- re-mint immediately before the live demo)")
