"""Who may work with which kind of application.

A form's kind decides everything: volunteer forms and applications belong to the
volunteers module and its `volunteers.*` permissions, beneficiary ones to the
beneficiaries module and `beneficiaries.*`. The applications module and the kind's
own module must both be on, so each request checks the kind it touches.
"""

from dataclasses import dataclass

from asgiref.sync import sync_to_async
from fastapi import HTTPException, status

from apps.applications.models import ApplicationForm
from apps.modules import gate
from apps.rbac.services import RBACService

KINDS = (ApplicationForm.Kind.VOLUNTEER, ApplicationForm.Kind.BENEFICIARY)
PERMISSION_PREFIX = {"volunteer": "volunteers", "beneficiary": "beneficiaries"}
APPLICATIONS_MODULE = "applications"
MODULE = {"volunteer": "volunteers", "beneficiary": "beneficiaries"}


def permission(kind: str, action: str) -> str:
    return f"{PERMISSION_PREFIX[kind]}.{action}"


def modules_on(kind: str, modules: frozenset[str]) -> bool:
    return APPLICATIONS_MODULE in modules and MODULE[kind] in modules


@dataclass(frozen=True)
class KindAccess:
    permissions: frozenset[str]
    modules: frozenset[str]

    def module_on(self, kind: str) -> bool:
        return modules_on(kind, self.modules)

    def can(self, kind: str, action: str) -> bool:
        return self.module_on(kind) and permission(kind, action) in self.permissions

    def kinds(self, action: str = "view") -> list[str]:
        return [kind for kind in KINDS if self.can(kind, action)]

    def require(self, kind: str, action: str) -> None:
        if not self.module_on(kind):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="error.platform.module_disabled")
        if permission(kind, action) not in self.permissions:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="error.auth.permission_denied")


def access_sync(user, charity) -> KindAccess:
    # Owners get the whole catalog from get_user_permissions.
    perms = frozenset(RBACService.get_user_permissions(user, charity))
    return KindAccess(perms, frozenset(gate.charity_access_sync(charity.id).modules))


async def access_for(user, charity) -> KindAccess:
    return await sync_to_async(access_sync)(user, charity)
