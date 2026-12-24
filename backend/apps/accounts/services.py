"""Ending an account's sessions."""

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import RefreshTokenFamily, User


def revoke_sessions(user: User, reason: str = "") -> int:
    """Sign the account out everywhere: every access and refresh token issued so far stops working.
    Returns the new token version (also set on `user`)."""
    with transaction.atomic():
        User.objects.filter(pk=user.pk).update(token_version=F("token_version") + 1)
        # The token version alone already refuses their refresh tokens; closing the families keeps the
        # session list honest.
        RefreshTokenFamily.objects.filter(user=user, revoked_at__isnull=True).update(
            revoked_at=timezone.now(), revoked_reason=reason or RefreshTokenFamily.RevokedReason.SIGN_OUT_EVERYWHERE
        )
        user.token_version = User.objects.filter(pk=user.pk).values_list("token_version", flat=True).get()
    return user.token_version
