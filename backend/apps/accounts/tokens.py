"""Signed one-purpose links for an account: password reset and e-mail verification.

Both are `django.core.signing.TimestampSigner` tokens with their own salt, so one kind can
never be replayed as the other. A reset token also carries a fingerprint of the current
password hash: setting a new password (with this link or any other way) kills every reset
link issued before. A verification token carries a fingerprint of the address it verifies,
so changing the address kills it.
"""

from django.core import signing
from django.core.exceptions import ValidationError
from django.utils.crypto import constant_time_compare, salted_hmac

from apps.accounts.models import User

PASSWORD_RESET_SALT = "accounts.password-reset"
EMAIL_VERIFICATION_SALT = "accounts.email-verification"
PASSWORD_RESET_MAX_AGE_SECONDS = 60 * 60
EMAIL_VERIFICATION_MAX_AGE_SECONDS = 72 * 60 * 60


def _fingerprint(salt: str, value: str) -> str:
    return salted_hmac(salt, value).hexdigest()[:24]


def _sign(salt: str, user_id, fingerprint: str) -> str:
    return signing.TimestampSigner(salt=salt).sign_object({"u": str(user_id), "f": fingerprint}, compress=True)


def _unsign(salt: str, token: str, max_age: int) -> dict | None:
    try:
        payload = signing.TimestampSigner(salt=salt).unsign_object(token, max_age=max_age)
    except signing.BadSignature, ValueError, TypeError:
        return None
    return payload if isinstance(payload, dict) and payload.get("u") and payload.get("f") else None


def _active_user(user_id) -> User | None:
    try:
        return User.objects.filter(id=user_id, is_active=True).first()
    except ValidationError, ValueError, TypeError:  # not a UUID
        return None


def make_password_reset_token(user: User) -> str:
    return _sign(PASSWORD_RESET_SALT, user.id, _fingerprint(PASSWORD_RESET_SALT, user.password))


def user_for_password_reset(token: str) -> User | None:
    """The active account a still-valid, still-unused reset token belongs to."""
    payload = _unsign(PASSWORD_RESET_SALT, token, PASSWORD_RESET_MAX_AGE_SECONDS)
    user = _active_user(payload["u"]) if payload else None
    if user is None or not constant_time_compare(payload["f"], _fingerprint(PASSWORD_RESET_SALT, user.password)):
        return None
    return user


def make_email_verification_token(user: User) -> str:
    return _sign(EMAIL_VERIFICATION_SALT, user.id, _fingerprint(EMAIL_VERIFICATION_SALT, user.email))


def user_for_email_verification(token: str) -> User | None:
    payload = _unsign(EMAIL_VERIFICATION_SALT, token, EMAIL_VERIFICATION_MAX_AGE_SECONDS)
    user = _active_user(payload["u"]) if payload else None
    if user is None or not constant_time_compare(payload["f"], _fingerprint(EMAIL_VERIFICATION_SALT, user.email)):
        return None
    return user
