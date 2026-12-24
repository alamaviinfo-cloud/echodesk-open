"""Password reset and e-mail verification: the flows behind /auth/password-reset/* and /auth/verify-email/*."""

from asgiref.sync import sync_to_async
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts import tokens
from apps.accounts.services import revoke_sessions
from apps.mailer import messages

from .services import find_user_by_email_sync

MIN_PASSWORD_LENGTH = 8
RESET_TOKEN_INVALID = "error.auth.reset_token_invalid"
VERIFY_TOKEN_INVALID = "error.auth.verify_token_invalid"
WEAK_PASSWORD = "error.auth.weak_password"


class RecoveryError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _request_password_reset_sync(email: str, locale: str) -> None:
    user = find_user_by_email_sync(email)
    # Deactivated people get nothing; the caller answers the same either way, so nobody learns which addresses have an account.
    if user is None or not user.is_active:
        return
    token = tokens.make_password_reset_token(user)
    messages.queue_password_reset(user, token, valid_minutes=tokens.PASSWORD_RESET_MAX_AGE_SECONDS // 60, locale=locale)


def _confirm_password_reset_sync(token: str, password: str) -> None:
    with transaction.atomic():
        user = tokens.user_for_password_reset(token)
        if user is None:
            raise RecoveryError(RESET_TOKEN_INVALID)
        if len(password) < MIN_PASSWORD_LENGTH:
            raise RecoveryError(WEAK_PASSWORD)
        try:
            validate_password(password, user)
        except ValidationError:
            raise RecoveryError(WEAK_PASSWORD)
        user.set_password(password)
        fields = ["password"]
        # The link reached them through this mailbox, which proves they read it.
        if user.email_verified_at is None:
            user.email_verified_at = timezone.now()
            fields.append("email_verified_at")
        user.save(update_fields=fields)
        # Whoever knew the old password (or holds a stolen token) is signed out everywhere.
        revoke_sessions(user)


def _request_email_verification_sync(user, locale: str) -> None:
    token = tokens.make_email_verification_token(user)
    messages.queue_email_verification(
        user, token, valid_hours=tokens.EMAIL_VERIFICATION_MAX_AGE_SECONDS // 3600, locale=locale
    )


def _confirm_email_verification_sync(token: str):
    user = tokens.user_for_email_verification(token)
    if user is None:
        raise RecoveryError(VERIFY_TOKEN_INVALID)
    if user.email_verified_at is None:
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])
    return user


request_password_reset = sync_to_async(_request_password_reset_sync)
confirm_password_reset = sync_to_async(_confirm_password_reset_sync)
request_email_verification = sync_to_async(_request_email_verification_sync)
confirm_email_verification = sync_to_async(_confirm_email_verification_sync)
