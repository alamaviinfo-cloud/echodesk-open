"""What the caller may do in the orphan module.

None of the codenames ends in `.view`, so the broad Member and Manager roles do not get them on their own: an
organization hands them out on purpose.

- `orphans.program` — the programme team: list and files; identity, health and document files stay hidden
- `orphans.edit` — edit every file; `orphans.edit_assigned` — only the files one is the responsible worker of
- `orphans.identity` — identity fields and document files (step-up, every open in the access log)
- `orphans.health` — health fields (every read in the access log)
- `orphans.decide` — decisions on the programme status (never one's own proposal)
- `orphans.protection` — protection officer: the sealed concerns
- `orphans.settings` — organization settings, custom fields, the access log
- `orphans.import` — table import and its rollback
- `orphans.export` — the list export (safe fields)
"""

from dataclasses import dataclass
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import Depends, HTTPException

from api.dependencies import get_charity_from_path, get_current_user
from apps.orphans import stepup
from apps.rbac.services import RBACService

from .common import domain

PREFIX = "orphans."
PERMISSIONS = (
    "program", "edit", "edit_assigned", "identity", "health", "decide", "protection", "settings", "import", "export",
)  # fmt: skip
EVERY = tuple(f"{PREFIX}{name}" for name in PERMISSIONS)


@dataclass(frozen=True)
class OrphanAccess:
    user_id: UUID
    charity_id: UUID
    permissions: frozenset[str]

    def has(self, action: str) -> bool:
        return f"{PREFIX}{action}" in self.permissions

    @property
    def full_view(self) -> bool:
        return self.has("program")

    @property
    def sees_identity(self) -> bool:
        return self.full_view and self.has("identity")

    @property
    def sees_health(self) -> bool:
        return self.full_view and self.has("health")

    @property
    def edits_some(self) -> bool:
        return self.full_view and (self.has("edit") or self.has("edit_assigned"))

    def may_edit(self, orphan) -> bool:
        if not self.full_view:
            return False
        if self.has("edit"):
            return True
        return self.has("edit_assigned") and orphan.responsible_worker_id == self.user_id

    def require_full(self) -> None:
        if not self.full_view:
            raise HTTPException(status_code=403, detail="error.orphans.forbidden")

    def require_edit(self, orphan) -> None:
        if not self.may_edit(orphan):
            raise HTTPException(status_code=403, detail="error.orphans.edit_forbidden")

    def require(self, action: str) -> None:
        if not self.has(action):
            raise HTTPException(status_code=403, detail="error.orphans.forbidden")

    def require_identity(self) -> None:
        """Identity holders only, on a sign-in that unlocked the section."""
        if not self.sees_identity:
            raise HTTPException(status_code=403, detail="error.orphans.identity_forbidden")
        require_step_up(self)

    def require_health(self) -> None:
        if not self.sees_health:
            raise HTTPException(status_code=403, detail="error.orphans.health_forbidden")


def require_step_up(access: OrphanAccess) -> None:
    """The section lock of this sign-in (`apps.orphans.stepup`). Asked again here, not only at the router: identity is
    also opened by code that no orphan route leads to (the photo import)."""
    with domain():
        stepup.require(access.user_id, access.charity_id)


def access_sync(user, charity) -> OrphanAccess:
    # Owners get the whole catalog from get_user_permissions.
    permissions = frozenset(p for p in RBACService.get_user_permissions(user, charity) if p.startswith(PREFIX))
    return OrphanAccess(user.id, charity.id, permissions)


async def orphan_access(charity=Depends(get_charity_from_path), user=Depends(get_current_user)) -> OrphanAccess:
    """Route dependency: the caller's orphan permissions (the route's own permission check ran first)."""
    return await sync_to_async(access_sync)(user, charity)
