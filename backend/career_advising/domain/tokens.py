"""Signed tokens (HS256 JWT) for API access and e-mail verification (SEC-02, SEC-03).

Standard library only, so no extra dependency and the logic is unit-testable without Django.
Secret and lifetimes come from settings (environment), never from source code.
"""
import base64
import hashlib
import hmac
import json
import time

ACCESS, VERIFY = "access", "verify"
_HEADER = {"alg": "HS256", "typ": "JWT"}


class TokenError(Exception):
    """The token is missing, malformed, signed with another key, of another type, or expired."""


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(signing_input: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), signing_input.encode("ascii"), hashlib.sha256).digest())


def encode(payload: dict, secret: str) -> str:
    head = _b64(json.dumps(_HEADER, separators=(",", ":")).encode())
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    signing_input = f"{head}.{body}"
    return f"{signing_input}.{_sign(signing_input, secret)}"


def decode(token, secret: str, expected_type: str, now=None) -> dict:
    """Return the claims or raise TokenError. `now` (epoch seconds) is injectable for tests."""
    if not isinstance(token, str) or token.count(".") != 2:
        raise TokenError("malformed")
    head_b64, body_b64, sig = token.split(".")
    try:
        header = json.loads(_unb64(head_b64))
        claims = json.loads(_unb64(body_b64))
    except (ValueError, UnicodeDecodeError):
        raise TokenError("malformed")
    if not isinstance(header, dict) or header.get("alg") != "HS256":
        raise TokenError("unsupported algorithm")
    if not isinstance(claims, dict):
        raise TokenError("malformed")
    if not hmac.compare_digest(sig, _sign(f"{head_b64}.{body_b64}", secret)):
        raise TokenError("bad signature")
    if claims.get("typ") != expected_type:
        raise TokenError("wrong token type")
    exp = claims.get("exp")
    if not isinstance(exp, (int, float)) or (now if now is not None else time.time()) >= exp:
        raise TokenError("expired")
    if not claims.get("sub"):
        raise TokenError("no subject")
    return claims


def make_access_token(user_id, role, secret, ttl_seconds, now=None) -> str:
    issued = int(now if now is not None else time.time())
    return encode({"sub": str(user_id), "role": role, "typ": ACCESS, "iat": issued, "exp": issued + ttl_seconds}, secret)


def make_verification_token(user_id, secret, ttl_seconds, now=None) -> str:
    issued = int(now if now is not None else time.time())
    return encode({"sub": str(user_id), "typ": VERIFY, "iat": issued, "exp": issued + ttl_seconds}, secret)
