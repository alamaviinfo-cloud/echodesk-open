"""Abuse protection and privacy helpers for surveys (the application forms' pattern, own salts and purposes).

- **Form ticket**: the public survey hands out a signed, timestamped ticket; a response needs one at least
  `MIN_FILL_SECONDS` old (bots post at once) and at most a day old. No third-party captcha.
- **Keyed hashes**: the public device key (one response per person), the person of an anonymous internal survey
  and the IP kept for abuse handling are stored as HMACs with the server secret, never in clear.
"""

import hashlib
import hmac
import secrets
import time

from django.core import signing

from config import settings as app_settings

TICKET_SALT = "surveys.form-ticket"
MIN_FILL_SECONDS = 3
MAX_TICKET_AGE_SECONDS = 24 * 60 * 60


def _secret() -> str:
    return app_settings.secret_key.get_secret_value()


def issue_ticket(public_token: str) -> str:
    nonce = secrets.token_urlsafe(12)
    return signing.dumps({"s": public_token, "t": int(time.time()), "n": nonce}, key=_secret(), salt=TICKET_SALT)


def claim_ticket(ticket: str) -> bool:
    """A ticket takes one response: the first claim wins (atomic cache add), a reused one is refused."""
    from django.core.cache import cache

    payload = signing.loads(ticket, key=_secret(), salt=TICKET_SALT, max_age=MAX_TICKET_AGE_SECONDS)
    return cache.add(f"survey-ticket:{payload.get('n') or ticket[-32:]}", 1, timeout=MAX_TICKET_AGE_SECONDS)


def ticket_problem(ticket: str, public_token: str, now: float | None = None) -> str | None:
    """None when the ticket is fine, else the error code to answer with."""
    try:
        payload = signing.loads(ticket or "", key=_secret(), salt=TICKET_SALT, max_age=MAX_TICKET_AGE_SECONDS)
    except signing.SignatureExpired:
        return "error.surveys.form_expired"
    except signing.BadSignature:
        return "error.surveys.invalid_ticket"
    if payload.get("s") != public_token:
        return "error.surveys.invalid_ticket"
    if (now or time.time()) - int(payload.get("t") or 0) < MIN_FILL_SECONDS:
        return "error.surveys.too_fast"
    return None


def _keyed_hash(purpose: str, value: str) -> str:
    return hmac.new(_secret().encode(), f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def respondent_hash(survey_id, value: str) -> str:
    """One-per-person without storing who: the survey and a person id (anonymous internal) or a device key."""
    return _keyed_hash(f"surveys.respondent.{survey_id}", value) if value else ""


def ip_hash(ip: str) -> str:
    return _keyed_hash("surveys.ip", ip) if ip else ""
