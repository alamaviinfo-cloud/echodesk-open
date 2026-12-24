"""What one person may do with household assessments in one organization, read once per request."""

from dataclasses import dataclass, field

from asgiref.sync import sync_to_async
from fastapi import Depends, HTTPException

from api.dependencies import get_charity_from_path, get_current_user
from apps.assessments.sensitive import SPECIAL_GROUPS, SPECIAL_PERMISSIONS
from apps.orphans import shield
from apps.rbac.services import RBACService

from . import roster

VIEW = "assessments.view"
COLLECT = "assessments.collect"
MANAGE = "assessments.manage"
VIEW_SENSITIVE = "assessments.view_sensitive"
# One narrow permission per special-category group (`apps/assessments/sensitive.py`), never in the Admin template.
VIEW_IDENTITY = SPECIAL_PERMISSIONS["identity"]
VIEW_HEALTH = SPECIAL_PERMISSIONS["health"]
VIEW_PROTECTION = SPECIAL_PERMISSIONS["protection"]
EXPORT_SENSITIVE = "assessments.export_sensitive"
ALL = (VIEW, COLLECT, MANAGE, VIEW_SENSITIVE, *SPECIAL_PERMISSIONS.values(), EXPORT_SENSITIVE)


@dataclass(frozen=True)
class Viewer:
    user: object
    view: bool = False
    collect: bool = False
    manage: bool = False
    sensitive: bool = False
    # The special-category groups this person sees ("identity", "health", "protection").
    special: frozenset = field(default_factory=frozenset)
    export_sensitive: bool = False
    beneficiaries_view: bool = False
    # May see children with an orphan file (`apps/orphans/shield.py`).
    children: bool = False
    # Which person of the register a roster row is. Without this right to see the children it is told for no row at all
    # where child files are in use: one row without it would name the child (`roster.shown_link`).
    links: bool = False

    @property
    def reads(self) -> bool:
        return self.view or self.collect or self.manage

    def sees(self, group: str) -> bool:
        return group in self.special

    @property
    def sees_all(self) -> bool:
        """Every level of an assessment in view (a new version from a saved one needs it)."""
        return self.sensitive and self.special >= frozenset(SPECIAL_GROUPS)


def viewer_sync(user, charity) -> Viewer:
    children = shield.sees_orphan_children(user, charity)
    links = roster.shows_links(charity, children)
    if RBACService.is_owner(user, charity):
        return Viewer(
            user, view=True, collect=True, manage=True, sensitive=True, special=frozenset(SPECIAL_GROUPS),
            export_sensitive=True, beneficiaries_view=True, children=children, links=links,
        )  # fmt: skip
    granted = RBACService.get_user_permissions(user, charity)
    return Viewer(
        user,
        view=VIEW in granted,
        collect=COLLECT in granted,
        manage=MANAGE in granted,
        sensitive=VIEW_SENSITIVE in granted,
        special=frozenset(group for group, codename in SPECIAL_PERMISSIONS.items() if codename in granted),
        export_sensitive=EXPORT_SENSITIVE in granted,
        beneficiaries_view="beneficiaries.view" in granted,
        children=children,
        links=links,
    )


async def current_viewer(charity=Depends(get_charity_from_path), user=Depends(get_current_user)) -> Viewer:
    return await sync_to_async(viewer_sync)(user, charity)


def need(allowed: bool) -> None:
    if not allowed:
        raise HTTPException(status_code=403, detail="error.auth.permission_denied")
