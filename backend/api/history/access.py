"""Who may read and undo which history.

- `history.view_all`: the whole organization's history.
- Anyone else: their own changes, or one record's history when they may see that record.
- Undo: `history.revert` undoes anything undoable; without it, people undo their own changes in areas they may edit.

Whatever these rights say, rows of records the person may not see stay out (`api.history.services.hidden_rows_q`), and
so does every model the registry does not track.
"""

from apps.history.models import ChangeLog
from apps.history.registry import generic_write_allowed
from apps.rbac.services import RBACService

VIEW_ALL = "history.view_all"
REVERT_ANY = "history.revert"

# The records whose own history may be opened with their module's view permission. A model missing here opens only with
# `history.view_all`.
ROOT_VIEW_PERMISSION = {
    "volunteers.Volunteer": "volunteers.view",
    "teams.Team": "teams.view",
    "beneficiaries.Beneficiary": "beneficiaries.view",
    "beneficiaries.BeneficiaryHousehold": "beneficiaries.view",
    "tasks.Task": "tasks.view",
    "tasks.TaskBoard": "tasks.view",
    "files.CharityFile": "files.view",
    "surveys.Survey": "surveys.view",
}

# Rows of these models are listed only to holders of one of the permissions, on top of the list's own rule: a
# household's history (`beneficiaries.view`) lists its assessment versions, whose values are the assessment module's.
_ASSESSMENT_READERS = ("assessments.view", "assessments.collect", "assessments.manage")
MODEL_VIEW_PERMISSIONS = {
    "assessments.HouseholdAssessment": _ASSESSMENT_READERS,
    "assessments.AssessmentMember": _ASSESSMENT_READERS,
}

# Registry module → permissions of which one is enough to undo one's own change there. A module missing here is undone
# only with `history.revert`.
MODULE_EDIT_PERMISSIONS = {
    "volunteers": ["volunteers.edit", "teams.edit"],
    "beneficiaries": ["beneficiaries.edit"],
    "tasks": ["tasks.manage", "tasks.manage_boards"],
    "files": ["files.edit"],
    "settings": ["charity.edit"],
    "applications": ["volunteers.edit", "beneficiaries.edit"],
    "surveys": ["surveys.manage"],
    "autonotify": ["autonotify.manage"],
}


def founds_organization(entry) -> bool:
    """The first entry of an organization: undoing it would delete the organization with everything in it."""
    return entry.model_label == "tenants.Charity" and entry.action == ChangeLog.Action.CREATE


def has_sync(user, charity, *codenames: str) -> bool:
    return RBACService.is_owner(user, charity) or RBACService.has_any_permission(user, charity, list(codenames))


def sees_all_sync(user, charity) -> bool:
    return has_sync(user, charity, VIEW_ALL)


def may_view_root_sync(user, charity, root_model: str) -> bool:
    """The permission side only; the caller checks the record itself."""
    codename = ROOT_VIEW_PERMISSION.get(root_model)
    return codename is not None and has_sync(user, charity, codename)


def hidden_models_sync(user, charity) -> list[str]:
    """The `MODEL_VIEW_PERMISSIONS` models whose rows this person's history lists leave out."""
    allowed = {codenames: has_sync(user, charity, *codenames) for codenames in set(MODEL_VIEW_PERMISSIONS.values())}
    return [label for label, codenames in MODEL_VIEW_PERMISSIONS.items() if not allowed[codenames]]


class Reverter:
    """Answers "may this person undo that entry?" with the permission lookups done once."""

    def __init__(self, user, charity):
        self.user = user
        self.charity = charity
        self.any = has_sync(user, charity, REVERT_ANY)
        self._module_cache: dict[str, bool] = {}

    def _edits(self, module: str) -> bool:
        if module not in self._module_cache:
            codenames = MODULE_EDIT_PERMISSIONS.get(module)
            self._module_cache[module] = bool(codenames) and has_sync(self.user, self.charity, *codenames)
        return self._module_cache[module]

    def may_revert(self, entry) -> bool:
        if not entry.revertable or entry.reverted_at or not generic_write_allowed(entry.model_label):
            return False
        if self.any:
            return True
        return entry.actor_id == self.user.id and self._edits(entry.module)
