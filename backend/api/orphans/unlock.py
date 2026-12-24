"""The section lock gate (`apps.orphans.stepup`): a router dependency on every orphan route. 403
`error.orphans.step_up_required` until this sign-in unlocks the section; every request moves the unlock's end.

The step-up routes themselves (`/orphans/step-up`) pass: they are how a locked section opens.
"""

from asgiref.sync import sync_to_async
from fastapi import Depends, Request

from api.dependencies import get_charity_from_path, get_current_user
from apps.orphans import stepup
from apps.rbac.services import RBACService

from .access import EVERY
from .common import domain

STEP_UP_PATH_SUFFIX = "/orphans/step-up"
# Who may unlock: every orphan permission, and `assessments.manage` (photo import of household forms). The step-up
# routes ask for the same.
UNLOCK_PERMISSIONS = frozenset(EVERY) | {"assessments.manage"}


def _check(user, charity) -> None:
    if not UNLOCK_PERMISSIONS & set(RBACService.get_user_permissions(user, charity)):
        # The route's own permission check refuses next, with the answer it gives everywhere: someone who may not
        # unlock is not told about the lock.
        return
    with domain():
        stepup.require(user.pk, charity.id)


async def require_section_unlock(
    request: Request, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
) -> None:
    if getattr(request.scope.get("route"), "path", "").endswith(STEP_UP_PATH_SUFFIX):
        return
    await sync_to_async(_check)(user, charity)


SECTION_LOCK = Depends(require_section_unlock)
