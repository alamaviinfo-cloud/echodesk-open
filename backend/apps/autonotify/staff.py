"""The organization's own staff as recipients (who reviews an application, a responsible worker): `user:<id>` refs."""

from apps.autonotify.contracts import Recipient

PREFIX = "user:"


def recipient(user) -> Recipient:
    """A staff member as a recipient (the organization's language; no consent record: it is their work)."""
    name = f"{user.first_name} {user.last_name}".strip()
    return Recipient(ref=f"{PREFIX}{user.pk}", name=name, email=user.email if user.is_active else "")


def member_id(charity, ref: str) -> str:
    """The user id behind a staff ref, only while that person is an active member here; "" otherwise."""
    from apps.tenants.models import Membership

    if not ref.startswith(PREFIX):
        return ""
    user_id = ref.removeprefix(PREFIX)
    active = Membership.objects.filter(
        charity=charity, user_id=user_id, status=Membership.Status.ACTIVE, user__is_active=True
    )
    return user_id if active.exists() else ""


def names(charity, refs) -> dict[str, str]:
    """Display names of `user:<id>` refs that are (or were) members of this organization."""
    from apps.tenants.models import Membership

    ids = [ref.removeprefix(PREFIX) for ref in refs if ref.startswith(PREFIX)]
    if not ids:
        return {}
    rows = Membership.objects.filter(charity=charity, user_id__in=ids).select_related("user")
    return {f"{PREFIX}{m.user_id}": m.user.full_name for m in rows}
