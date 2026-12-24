"""Time-based one-time passwords (RFC 6238 over RFC 4226 HOTP), the way authenticator apps make them.

HMAC-SHA1, 6 digits, 30-second steps — the defaults every authenticator app (Google
Authenticator, Microsoft Authenticator, 1Password…) uses when the otpauth URI names no others.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote, urlencode

STEP_SECONDS = 30
DIGITS = 6
# Steps accepted on either side of now: phones whose clock is up to ~30 s off still work.
DRIFT_STEPS = 1
SECRET_BYTES = 20


def generate_secret() -> str:
    """A new shared secret, base32 without padding (what authenticator apps expect)."""
    return base64.b32encode(secrets.token_bytes(SECRET_BYTES)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    cleaned = secret.strip().replace(" ", "").upper()
    return base64.b32decode(cleaned + "=" * (-len(cleaned) % 8))


def hotp(secret: str, counter: int, digits: int = DIGITS) -> str:
    digest = hmac.new(_key(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10**digits)).zfill(digits)


def step_at(for_time: float | None = None) -> int:
    return int((time.time() if for_time is None else for_time) // STEP_SECONDS)


def totp(secret: str, for_time: float | None = None, digits: int = DIGITS) -> str:
    return hotp(secret, step_at(for_time), digits)


def matching_step(
    secret: str, code: str, *, for_time: float | None = None, after_step: int | None = None
) -> int | None:
    """The time step `code` belongs to (now ± drift), or None. Steps at or before `after_step`
    (the last one already used) never match, so a code works once."""
    code = "".join(ch for ch in str(code) if ch.isdigit())
    if len(code) != DIGITS:
        return None
    now = step_at(for_time)
    for step in range(now - DRIFT_STEPS, now + DRIFT_STEPS + 1):
        if after_step is not None and step <= after_step:
            continue
        if hmac.compare_digest(hotp(secret, step), code):
            return step
    return None


def provisioning_uri(secret: str, *, account: str, issuer: str) -> str:
    """The otpauth:// URI the QR code carries (Key Uri Format)."""
    label = quote(f"{issuer}:{account}", safe="@:")
    query = urlencode({"secret": secret, "issuer": issuer, "digits": DIGITS, "period": STEP_SECONDS})
    return f"otpauth://totp/{label}?{query}"
