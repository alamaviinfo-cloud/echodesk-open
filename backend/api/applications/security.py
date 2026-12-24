"""Abuse protection and privacy helpers for the public application forms.

- **Form ticket**: the public form hands out a signed, timestamped ticket; a
  submission needs one that is at least `MIN_FILL_SECONDS` old (bots post at
  once) and at most a day old. No third-party captcha.
- **Reference code**: what the applicant keeps to check their status; unambiguous
  characters only (no O/0, I/1), shown as XXXX-XXXX.
- **Keyed hashes**: the phone/e-mail used for the status check and the IP kept for
  abuse handling are stored as HMACs with the server secret, never in clear.
"""

import hashlib
import hmac
import re
import secrets
import time

from django.core import signing

from config import settings as app_settings

TICKET_SALT = "applications.form-ticket"
MIN_FILL_SECONDS = 3
MAX_TICKET_AGE_SECONDS = 24 * 60 * 60
REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_NON_DIGITS = re.compile(r"\D")


def _secret() -> str:
    return app_settings.secret_key.get_secret_value()


def issue_ticket(public_token: str) -> str:
    return signing.dumps({"f": public_token, "t": int(time.time())}, key=_secret(), salt=TICKET_SALT)


def ticket_problem(ticket: str, public_token: str, now: float | None = None) -> str | None:
    """None when the ticket is fine, else the error code to answer with."""
    try:
        payload = signing.loads(ticket or "", key=_secret(), salt=TICKET_SALT, max_age=MAX_TICKET_AGE_SECONDS)
    except signing.SignatureExpired:
        return "error.applications.form_expired"
    except signing.BadSignature:
        return "error.applications.invalid_ticket"
    if payload.get("f") != public_token:
        return "error.applications.invalid_ticket"
    elapsed = (now or time.time()) - int(payload.get("t") or 0)
    if elapsed < MIN_FILL_SECONDS:
        return "error.applications.too_fast"
    return None


def new_reference_code() -> str:
    chars = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))
    return f"{chars[:4]}-{chars[4:]}"


def normalize_reference_code(raw: str) -> str:
    chars = re.sub(r"[^A-Z0-9]", "", (raw or "").upper())
    return f"{chars[:4]}-{chars[4:8]}" if len(chars) == 8 else ""


def normalize_phone(raw: str) -> str:
    """Digits of a phone number without the country/trunk prefix, so "+90 555 000 00 01",
    "0555 000 0001" and "5550000001" compare equal. Empty when it is too short to be one."""
    from apps.common.contacts import ASCII_DIGITS

    digits = _NON_DIGITS.sub("", (raw or "").translate(ASCII_DIGITS))
    if len(digits) < 7:
        return ""
    return digits[-10:]


def _keyed_hash(purpose: str, value: str) -> str:
    key = _secret().encode()
    return hmac.new(key, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def contact_hash(kind: str, value: str) -> str:
    """kind: "phone" (normalized digits) or "email" (lower-cased)."""
    return _keyed_hash(f"applications.contact.{kind}", value) if value else ""


def ip_hash(ip: str) -> str:
    return _keyed_hash("applications.ip", ip) if ip else ""


def same_hash(expected: str, given: str) -> bool:
    # Compared even when nothing was found (expected=""), so a miss takes as long as a hit.
    return hmac.compare_digest(expected or "0" * 64, given or "1" * 64) and bool(expected)
