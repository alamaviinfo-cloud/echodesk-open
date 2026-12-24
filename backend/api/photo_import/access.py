"""Who may do what with the photo import. It has no permissions of its own: the import permissions decide.

- list mode: `orphans.import` + `orphans.program` + `orphans.edit` — exactly the orphan table import's gate;
- form mode: `assessments.manage` — the assessment table import's gate;
- document mode: `orphans.import` + `orphans.program` + `orphans.identity` + editing the chosen file
  (`orphans.edit`, or `orphans.edit_assigned` for one's own files) and the sign-in's step-up, as for document files;
- the organization's switch: an owner with `orphans.settings`, because it lets papers about children leave for the AI
  provider and spends money; the access log: `orphans.settings`.

Read again at every request and when the job runs. Only an active membership counts.
"""

from dataclasses import dataclass

from fastapi import HTTPException

from api.orphans.access import OrphanAccess
from apps.rbac.services import RBACService

from .fields import Sight

MODE_FORBIDDEN = "error.photo_import.mode_forbidden"
TOGGLE_FORBIDDEN = "error.photo_import.toggle_forbidden"
LOG_FORBIDDEN = "error.photo_import.log_forbidden"


@dataclass(frozen=True)
class Caller:
    user: object
    charity: object
    permissions: frozenset
    is_owner: bool = False

    def has(self, *codenames: str) -> bool:
        return all(codename in self.permissions for codename in codenames)

    @property
    def orphan_access(self) -> OrphanAccess:
        return OrphanAccess(
            self.user.id, self.charity.id, frozenset(p for p in self.permissions if p.startswith("orphans."))
        )

    def may(self, mode: str) -> bool:
        if mode == "list":
            return self.has("orphans.import", "orphans.program", "orphans.edit")
        if mode == "form":
            return self.has("assessments.manage")
        if mode == "document":
            return self.has("orphans.import", "orphans.program", "orphans.identity") and (
                self.has("orphans.edit") or self.has("orphans.edit_assigned")
            )
        return False

    def modes(self) -> dict[str, bool]:
        return {mode: self.may(mode) for mode in ("form", "list", "document")}

    @property
    def may_toggle(self) -> bool:
        return self.is_owner and self.has("orphans.settings")

    @property
    def may_view_log(self) -> bool:
        return self.has("orphans.settings")

    def require(self, mode: str) -> None:
        if not self.may(mode):
            raise HTTPException(status_code=403, detail=MODE_FORBIDDEN)

    def sight(self, mode: str) -> Sight:
        """Which guarded fields this person sees in a draft of `mode` (a field they may not see is never read)."""
        if mode == "form":
            from apps.assessments.sensitive import SPECIAL_PERMISSIONS

            special = frozenset(
                group for group, codename in SPECIAL_PERMISSIONS.items() if codename in self.permissions
            )
            # The special `identity` group (migration, legal status) opens with `assessments.view_identity`, the
            # group's own permission; `orphans.identity` is a child file's right, never an assessment's.
            return Sight(
                identity="identity" in special, sensitive=self.has("assessments.view_sensitive"), special=special
            )
        return Sight(identity=self.has("orphans.program", "orphans.identity"))

    def sees_sources(self, mode: str) -> bool:
        """An approved list's or form's pages stay as source scans of its batch; the paper may show any value of it,
        so only the mode's narrowest sight sees them: a list's identity readers, a form's readers of the sensitive
        level and of every special group."""
        if mode == "list":
            return self.sight("list").identity
        if mode == "form":
            from apps.assessments.sensitive import SPECIAL_PERMISSIONS

            return self.has("assessments.view_sensitive", *SPECIAL_PERMISSIONS.values())
        return True

    def assessment_viewer(self):
        from api.assessments.access import viewer_sync

        return viewer_sync(self.user, self.charity)


def staff_permissions(user, charity) -> frozenset | None:
    """The person's permissions while they are active staff of the organization; None otherwise (someone who left)."""
    from apps.tenants.models import Membership

    if not Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).exists():
        return None
    return frozenset(RBACService.get_user_permissions(user, charity))


def caller_sync(user, charity) -> Caller:
    permissions = staff_permissions(user, charity)
    if permissions is None:
        return Caller(user=user, charity=charity, permissions=frozenset())
    return Caller(user, charity, permissions, is_owner=RBACService.is_owner(user, charity))


def require_toggle(caller: Caller) -> None:
    if not caller.may_toggle:
        raise HTTPException(status_code=403, detail=TOGGLE_FORBIDDEN)


def require_log(caller: Caller) -> None:
    if not caller.may_view_log:
        raise HTTPException(status_code=403, detail=LOG_FORBIDDEN)
