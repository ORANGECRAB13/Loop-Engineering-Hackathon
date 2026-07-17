"""Tiny self-hosted OIDC discovery + JWKS endpoint.

Pomerium (identity_provider: generic OIDC) fetches
{ISSUER}/.well-known/openid-configuration and then {ISSUER}/jwks.json to
verify the signature of bearer JWTs presented by headless agent clients
(bearer_token_format: idp_identity_token). We never exercise the
authorization_code / browser-login endpoints below -- agents mint their
own JWT locally (src/mint_token.py) and present it directly, so Pomerium
validates the token's signature + claims without any interactive redirect.

Runs on the host at port 9100; the Pomerium container reaches it at
http://host.docker.internal:9100.
"""
from fastapi import FastAPI

from src.jwt_keys import jwks_dict

ISSUER = "http://host.docker.internal:9100"

app = FastAPI()


@app.get("/.well-known/openid-configuration")
def discovery():
    return {
        "issuer": ISSUER,
        "authorization_endpoint": f"{ISSUER}/authorize",  # unused (headless bearer flow only)
        "token_endpoint": f"{ISSUER}/token",              # unused (headless bearer flow only)
        "jwks_uri": f"{ISSUER}/jwks.json",
        "userinfo_endpoint": f"{ISSUER}/userinfo",
        "response_types_supported": ["code", "id_token"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "scopes_supported": ["openid", "profile", "email", "docs:read"],
        "claims_supported": ["sub", "email", "scope", "role"],
    }


@app.get("/jwks.json")
def jwks():
    return jwks_dict()


@app.get("/userinfo")
def userinfo():
    # Not used by the bearer-token verification path; present for OIDC completeness.
    return {}
