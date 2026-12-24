"""The e-mails the product sends, built from the records they are about.

Callers hand over the record; this module knows each template's context, the link
into the web app and how long it stays valid.
"""

from django.contrib.auth import get_user_model

from apps.mailer.services import format_date, frontend_link, normalize_locale, queue_email

# System role names as the web app shows them (roles.systemNames in the frontend locales).
# Staff is the narrow default role, Member the broad one.
_SYSTEM_ROLE_NAMES = {
    "tr": {
        "Owner": "Sahip",
        "Admin": "Yönetici",
        "Manager": "Müdür",
        "Member": "Çalışan (geniş)",
        "Staff": "Çalışan",
    },
    "en": {
        "Owner": "Owner",
        "Admin": "Administrator",
        "Manager": "Manager",
        "Member": "Staff (broad)",
        "Staff": "Staff",
    },
}


def invitation_link(invitation) -> str:
    """The link only this e-mail carries: the token `apps.tenants.invitation_tokens.issue` just made."""
    token = getattr(invitation, "plain_token", "")
    if not token:
        raise ValueError("issue the invitation's token (apps.tenants.invitation_tokens.issue) before e-mailing it")
    return frontend_link(f"/invite/{token}")


def _role_label(role, locale: str) -> str:
    if role is None:
        return ""
    if getattr(role, "is_system", False):
        return _SYSTEM_ROLE_NAMES[locale].get(role.name, role.name)
    return role.name


def _person_locale(user, charity) -> str:
    """The person's language, else the organization's, else English."""
    return normalize_locale(getattr(user, "locale", "") or getattr(charity, "default_locale", ""))


def _invitation_locale(invitation) -> str:
    invitee = get_user_model().objects.filter(email__iexact=invitation.email).first()
    return _person_locale(invitee, invitation.charity)


def _account_locale(user) -> str:
    """For e-mails about the account itself: the organization is the one the person joined first."""
    membership = user.memberships.select_related("charity").order_by("joined_at").first()
    return _person_locale(user, membership.charity if membership else None)


def queue_staff_invitation(invitation, *, locale: str = ""):
    """The invitation e-mail for a staff invitation (`invitation` with charity, role, invited_by loaded)."""
    locale = normalize_locale(locale) if locale else _invitation_locale(invitation)
    context = {
        "charity_name": invitation.charity.name,
        "inviter_name": invitation.inviter_name,
        "role_name": _role_label(invitation.role if invitation.role_id else None, locale),
        "expires_on": format_date(invitation.expires_at, locale),
        "invite_url": invitation_link(invitation),
    }
    return queue_email(invitation.email, "staff_invitation", context, locale=locale, charity=invitation.charity)


def queue_owner_invitation(invitation, *, locale: str = ""):
    """The e-mail that hands a new organization's owner their invitation."""
    locale = normalize_locale(locale) if locale else _invitation_locale(invitation)
    context = {
        "charity_name": invitation.charity.name,
        "expires_on": format_date(invitation.expires_at, locale),
        "invite_url": invitation_link(invitation),
    }
    return queue_email(invitation.email, "owner_invitation", context, locale=locale, charity=invitation.charity)


def queue_password_reset(user, token: str, *, valid_minutes: int, locale: str = ""):
    context = {
        "user_name": user.first_name,
        "valid_minutes": valid_minutes,
        "reset_url": frontend_link("/auth/reset-password", token=token),
    }
    return queue_email(user.email, "password_reset", context, locale=locale or _account_locale(user))


def queue_email_verification(user, token: str, *, valid_hours: int, locale: str = ""):
    context = {
        "user_name": user.first_name,
        "valid_hours": valid_hours,
        "verify_url": frontend_link("/auth/verify-email", token=token),
    }
    return queue_email(user.email, "email_verification", context, locale=locale or _account_locale(user))
