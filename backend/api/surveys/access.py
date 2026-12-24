"""Who may do what with surveys.

- `surveys.view`: surveys, results and the response table (sensitive answers hidden), responses on records.
- `surveys.manage`: build, distribute, open/close, delete, relink or delete responses, export; may also collect
  (to try a survey in the field) without being assigned.
- `surveys.collect`: field collection of the surveys one is assigned to.
- `surveys.view_sensitive`: answers to sensitive questions (every free-text question is one).
Answering an internal survey needs no permission: an active membership in the survey's audience.
"""

from dataclasses import dataclass

from asgiref.sync import sync_to_async

from apps.rbac.services import RBACService
from apps.tenants.models import Membership

VIEW = "surveys.view"
MANAGE = "surveys.manage"
COLLECT = "surveys.collect"
VIEW_SENSITIVE = "surveys.view_sensitive"


@dataclass(frozen=True)
class SurveyAccess:
    user_id: object
    permissions: frozenset[str]

    def can(self, codename: str) -> bool:
        return codename in self.permissions

    @property
    def sees_sensitive(self) -> bool:
        return VIEW_SENSITIVE in self.permissions

    @property
    def sees_beneficiaries(self) -> bool:
        """Names of linked beneficiaries / households only for those who may see the registry."""
        return "beneficiaries.view" in self.permissions


def access_sync(user, charity) -> SurveyAccess:
    # Owners get the whole catalog from get_user_permissions.
    return SurveyAccess(user.id, frozenset(RBACService.get_user_permissions(user, charity)))


async def access_for(user, charity) -> SurveyAccess:
    return await sync_to_async(access_sync)(user, charity)


def staff_membership(user, charity) -> Membership | None:
    return Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).first()
