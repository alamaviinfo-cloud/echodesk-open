"""Which members of the organization the orphan module works with."""

from django.db.models import Q


def active_members(charity):
    from apps.tenants.models import Membership

    return (
        Membership.objects.filter(charity=charity, status="active")
        .select_related("user")
        .order_by("user__first_name", "user__last_name")
    )


def holders_of(charity, codename: str) -> list:
    """Users who hold `codename` in this organization (owners always do)."""
    held = Q(role_assignments__role__permissions__codename=codename)
    return [m.user for m in active_members(charity).filter(Q(is_owner=True) | held).distinct()]
