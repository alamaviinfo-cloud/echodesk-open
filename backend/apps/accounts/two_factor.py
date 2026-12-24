"""Two-factor sign-in (TOTP authenticator app + recovery codes) for a user account.

    secret, uri = start_enrolment(user)          # show the QR (uri) and the secret to type in
    codes = confirm_enrolment(user, "123456")     # 2FA is on; show the 8 recovery codes once
    verify(user, "123456")                         # at sign-in: an app code or a recovery code
    disable(user, "123456")

The secret is encrypted with a key derived from SECRET_KEY: rotating SECRET_KEY makes every
enrolled authenticator unreadable — people then sign in with a recovery code and enrol again
(the recovery-code hashes do not depend on SECRET_KEY).
"""

import base64
import hashlib
import hmac
import secrets

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings as django_settings
from django.db import transaction
from django.utils import timezone

from apps.accounts import totp
from apps.accounts.models import User, UserTwoFactor
from apps.accounts.services import revoke_sessions

RECOVERY_CODE_COUNT = 8
_RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
_RECOVERY_LENGTH = 10
_PBKDF2_ITERATIONS = 60_000
_KEY_PURPOSE = b"accounts.two-factor-secret"

ALREADY_ENABLED = "error.auth.two_factor_already_enabled"
NOT_ENABLED = "error.auth.two_factor_not_enabled"
NOT_STARTED = "error.auth.two_factor_not_started"
INVALID_CODE = "error.auth.two_factor_invalid_code"


class TwoFactorError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _fernet() -> Fernet:
    key = hmac.new(django_settings.SECRET_KEY.encode(), _KEY_PURPOSE, hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def _encrypt(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def _decrypt(token: str) -> str | None:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken, ValueError:
        return None


# ── recovery codes ──


def _new_recovery_code() -> str:
    raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(_RECOVERY_LENGTH))
    return f"{raw[:5]}-{raw[5:]}"


def _normalize_recovery_code(code: str) -> str:
    return "".join(ch for ch in str(code).lower() if ch.isalnum())


def _hash_recovery_code(code: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", _normalize_recovery_code(code).encode(), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _recovery_code_matches(code: str, stored: str) -> bool:
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", _normalize_recovery_code(code).encode(), bytes.fromhex(salt_hex), int(iterations)
        )
    except ValueError, TypeError:
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _issue_recovery_codes(device: UserTwoFactor) -> list[str]:
    codes = [_new_recovery_code() for _ in range(RECOVERY_CODE_COUNT)]
    device.recovery_codes = [_hash_recovery_code(code) for code in codes]
    return codes


# ── state ──


def device_of(user: User) -> UserTwoFactor | None:
    return UserTwoFactor.objects.filter(user=user).first()


def is_enabled(user: User) -> bool:
    return UserTwoFactor.objects.filter(user=user, confirmed_at__isnull=False).exists()


def status(user: User) -> dict:
    device = device_of(user)
    enabled = bool(device and device.is_enabled)
    return {
        "enabled": enabled,
        "confirmed_at": device.confirmed_at if enabled else None,
        "recovery_codes_left": len(device.recovery_codes or []) if enabled else 0,
    }


def _issuer() -> str:
    from config import settings

    return settings.brand_name


# ── enrolment ──


def start_enrolment(user: User) -> tuple[str, str]:
    """A fresh secret for the authenticator app; replaces an unfinished enrolment."""
    with transaction.atomic():
        device = UserTwoFactor.objects.select_for_update().filter(user=user).first()
        if device and device.is_enabled:
            raise TwoFactorError(ALREADY_ENABLED)
        secret = totp.generate_secret()
        if device is None:
            device = UserTwoFactor(user=user)
        device.secret_encrypted = _encrypt(secret)
        device.last_used_step = None
        device.recovery_codes = []
        device.save()
    return secret, totp.provisioning_uri(secret, account=user.email, issuer=_issuer())


def confirm_enrolment(user: User, code: str) -> list[str]:
    """Turn 2FA on with a first code from the app; returns the recovery codes (shown once)."""
    with transaction.atomic():
        device = UserTwoFactor.objects.select_for_update().filter(user=user).first()
        if device is None:
            raise TwoFactorError(NOT_STARTED)
        if device.is_enabled:
            raise TwoFactorError(ALREADY_ENABLED)
        secret = _decrypt(device.secret_encrypted)
        step = totp.matching_step(secret, code) if secret else None
        if step is None:
            raise TwoFactorError(INVALID_CODE)
        device.last_used_step = step
        device.confirmed_at = timezone.now()
        codes = _issue_recovery_codes(device)
        device.save()
        # Sessions opened before 2FA (maybe by whoever made the person turn it on) end here.
        revoke_sessions(user)
    return codes


# ── sign-in and confirmation of sensitive actions ──


def _consume(device: UserTwoFactor, code: str) -> bool:
    secret = _decrypt(device.secret_encrypted)
    if secret:
        step = totp.matching_step(secret, code, after_step=device.last_used_step)
        if step is not None:
            device.last_used_step = step
            device.save(update_fields=["last_used_step", "updated_at"])
            return True
    for index, stored in enumerate(device.recovery_codes or []):
        if _recovery_code_matches(code, stored):
            device.recovery_codes = [c for i, c in enumerate(device.recovery_codes) if i != index]
            device.save(update_fields=["recovery_codes", "updated_at"])
            return True
    return False


def verify(user: User, code: str) -> bool:
    """A current app code or an unused recovery code (which is then spent)."""
    if not code:
        return False
    with transaction.atomic():
        device = UserTwoFactor.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
        return bool(device) and _consume(device, code)


def disable(user: User, code: str) -> None:
    with transaction.atomic():
        device = UserTwoFactor.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
        if device is None:
            raise TwoFactorError(NOT_ENABLED)
        if not _consume(device, code):
            raise TwoFactorError(INVALID_CODE)
        device.delete()
        revoke_sessions(user)


def regenerate_recovery_codes(user: User, code: str) -> list[str]:
    with transaction.atomic():
        device = UserTwoFactor.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
        if device is None:
            raise TwoFactorError(NOT_ENABLED)
        if not _consume(device, code):
            raise TwoFactorError(INVALID_CODE)
        codes = _issue_recovery_codes(device)
        device.save(update_fields=["recovery_codes", "updated_at"])
    return codes
