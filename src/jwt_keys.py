"""Shared RSA keypair for the demo mock-IdP.

Generates (once) a 2048-bit RSA keypair used to sign per-agent JWTs and
publishes the public half as a JWK so Pomerium can verify signatures via
the mock IdP's JWKS endpoint (identity_provider = generic OIDC).

This is a hackathon demo key, not a production secret -- it lives under
data/ and is regenerated fresh per environment (gitignored).
"""
import base64
import json
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

KEY_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
PRIVATE_KEY_PATH = os.path.join(KEY_DIR, "jwt_private_key.pem")
KID = "greenlight-demo-key-1"


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def get_or_create_private_key():
    os.makedirs(KEY_DIR, exist_ok=True)
    if os.path.exists(PRIVATE_KEY_PATH):
        with open(PRIVATE_KEY_PATH, "rb") as f:
            return serialization.load_pem_private_key(f.read(), password=None)

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    with open(PRIVATE_KEY_PATH, "wb") as f:
        f.write(pem)
    return key


def private_key_pem() -> bytes:
    key = get_or_create_private_key()
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def jwks_dict() -> dict:
    key = get_or_create_private_key()
    pub = key.public_key().public_numbers()
    jwk = {
        "kty": "RSA",
        "use": "sig",
        "alg": "RS256",
        "kid": KID,
        "n": _b64url_uint(pub.n),
        "e": _b64url_uint(pub.e),
    }
    return {"keys": [jwk]}


if __name__ == "__main__":
    get_or_create_private_key()
    print("Key ready at", PRIVATE_KEY_PATH)
    print(json.dumps(jwks_dict(), indent=2))
