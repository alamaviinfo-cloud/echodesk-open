"""What the caller may do in one organization: `GET /rbac/charities/{id}/my-permissions` and the
`permissions` part of `GET /charities/{id}/bootstrap`."""

from apps.rbac.services import RBACService
from apps.tenants.models import Membership


def my_permissions_sync(charity, user) -> dict:
    """Fields of `UserPermissionsOut`."""
    membership = Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).first()
    return {
        "user_id": user.id,
        "charity_id": charity.id,
        "roles": [role.name for role in RBACService.get_user_roles(user, charity)],
        "permissions": sorted(RBACService.get_user_permissions(user, charity)),
        "membership_id": membership.id if membership else None,
        "is_owner": bool(membership and membership.is_owner),
    }
