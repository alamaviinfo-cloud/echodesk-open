"""Orphan children outside the orphan module.

A child with an orphan file is a `Beneficiary` like any other, but who they are — and that they are an orphan — is
orphan-module data. Outside the orphan module they are left out of every beneficiary read that goes through
`visible()`: the beneficiaries module's lists, search, counts, record, status change, delete, notes, export, household
members and counts, aid records and feedback; files on the child's record. Other modules hide the link where they show
one (`hides()`, `hidden_child_ids()`: application review, survey responses) and the generic history leaves the child's
rows out (`history_visible()`).

Only one door opens them: the beneficiaries and files routers set `set_visible(sees_orphan_children(user, charity))`,
which opens them for someone holding `orphans.program` (owners included) on a sign-in that unlocked the orphan section.
Anything that does not set it — a job, any other module — sees the organization without them (fail closed: the flag
defaults to hidden).
"""

from contextvars import ContextVar

from django.db.models import Q

PROGRAM = "orphans.program"

_children_visible: ContextVar[bool] = ContextVar("orphan_children_visible", default=False)


def has_file_q(prefix: str = "") -> Q:
    """Rows that are (or belong to) a child with an orphan file; `prefix` reaches the beneficiary (`beneficiary__`)."""
    return Q(**{f"{prefix}orphan_file__isnull": False})


def sees_orphan_children(user, charity) -> bool:
    """`orphans.program` in this organization (owners hold it), on a sign-in that unlocked the orphan section."""
    from apps.rbac.services import RBACService

    from . import stepup

    if user is None or charity is None:
        return False
    # get_user_permissions gives owners the whole catalog.
    if PROGRAM not in RBACService.get_user_permissions(user, charity):
        return False
    return stepup.is_open(user.pk, charity.id)


def child_files_in_use(charity) -> bool:
    """Whether this organization works with child files at all: the module is on, or files are left from when it was."""
    from apps.modules.gate import module_enabled_sync

    from .models import OrphanFile

    return module_enabled_sync(charity.id, "orphans") or OrphanFile.objects.filter(charity=charity).exists()


def link_sees_orphan_children(user, charity) -> bool:
    """`sees_orphan_children` for a per-viewer link (no sign-in to check): while some sign-in of the person is
    unlocked (`stepup.links_open`)."""
    from apps.rbac.services import RBACService

    from . import stepup

    if user is None or charity is None or PROGRAM not in RBACService.get_user_permissions(user, charity):
        return False
    return stepup.links_open(user.pk, charity.id)


def set_visible(value: bool) -> None:
    _children_visible.set(bool(value))


def children_visible() -> bool:
    """Whether this request may see orphan children (the flag `set_visible` set; hidden by default)."""
    return _children_visible.get()


CHILD_HAS_FILE = "error.orphans.child_has_file"
# The delete of a household assessment version a done visit links to.
ASSESSMENT_HAS_VISIT = "error.orphans.assessment_has_visit"


def in_use_code(sees_children: bool, neutral: str, specific: str = CHILD_HAS_FILE) -> str:
    """The 409 code of a delete or undo that orphan-module data blocks (a child's orphan file, a done visit). That the
    data exists is itself orphan-module data, so only someone the shield lets see orphan children is told (`specific`);
    anyone else gets the area's own neutral "still in use" code (same status, same body)."""
    return specific if sees_children else neutral


# Orphan-module rows another module's delete or rollback may detach (SET_NULL) without that counting as "in use":
# - the sealed protection record: refusing because of it would tell the person it exists; it keeps the household code
#   and file number it was opened on (`ProtectionConcern.household_code`, `orphan_file_number`);
# - the derived links to a household assessment version: the score is recomputed after commit; a reassessment visit
#   keeps its date and outcome. Deleting a version that a done visit links to is refused instead
#   (`DELETE /assessments/{id}`, `ASSESSMENT_HAS_VISIT`); an import rollback still only detaches it.
DETACHED_WITHOUT_BLOCKING = frozenset({"orphans.ProtectionConcern", "orphans.OrphanScore", "orphans.OrphanVisit"})


def blocks_when_detached(model_label: str) -> bool:
    """Whether a row of this model that a delete would detach counts as a blocker (`collector.field_updates`)."""
    return model_label not in DETACHED_WITHOUT_BLOCKING


def hides_blocker(model_label: str, sees_children: bool) -> bool:
    """Whether a blocker of this model is named only as the area's neutral "linked records": every orphan-module model
    for someone the shield hides orphan children from, and the sealed protection track for everyone (nothing ever
    names it outside `orphans.protection`)."""
    if model_label.startswith("orphans.Protection"):
        return True
    return model_label.startswith("orphans.") and not sees_children


def without_children(qs, *, prefix: str = ""):
    """The queryset without orphan children, always, whatever the person holds."""
    return qs.exclude(has_file_q(prefix))


def visible(qs, *, prefix: str = ""):
    """The queryset without orphan children unless this request may see them."""
    return qs if _children_visible.get() else without_children(qs, prefix=prefix)


def hidden_child_ids(ids) -> set:
    """Of these beneficiary ids, the children with an orphan file this request may not see (none when it may).
    For serializers that name a linked beneficiary (survey answers, applications, feedback)."""
    wanted = {value for value in ids if value}
    if _children_visible.get() or not wanted:
        return set()
    from .models import OrphanFile

    return set(OrphanFile.objects.filter(child_id__in=wanted).values_list("child_id", flat=True))


def hides(beneficiary) -> bool:
    """Whether this request may not see this beneficiary (a child with an orphan file). `select_related` the
    beneficiary's `orphan_file` to spare a query per row."""
    return beneficiary is not None and not _children_visible.get() and hasattr(beneficiary, "orphan_file")


def child_has_file(beneficiary_id) -> bool:
    from .models import OrphanFile

    return OrphanFile.objects.filter(child_id=beneficiary_id).exists()


# A file the programme closed: its child's beneficiary record may then be archived from the beneficiaries side.
CLOSED_FILE_STATUSES = ("exited", "not_eligible")


def child_has_open_file(beneficiary_id) -> bool:
    from .models import OrphanFile

    return OrphanFile.objects.filter(child_id=beneficiary_id).exclude(status__in=CLOSED_FILE_STATUSES).exists()


def history_visible(qs, charity, user):
    """Generic-history rows as this person may see them: without a child's rows unless `sees_orphan_children`
    (the history routers set no flag)."""
    if sees_orphan_children(user, charity):
        return qs
    hidden = history_hidden_q(charity)
    return qs if hidden is None else qs.exclude(hidden)


def history_hidden_q(charity):
    """Generic-history rows about a child with an orphan file: the child's own beneficiary row, the rows filed under
    it (aid records, notes) and the feedback about the child, deleted ones too (the feedback list leaves it out as
    well). Rows about household members on an assessment go as a whole: they hold no readable value, and a decision on one
    of them by someone who sees the children would point at the child. `object_id` / `root_id` hold the id as text."""
    from apps.history.models import ChangeLog

    from .models import OrphanFile

    ids = [str(child_id) for child_id in OrphanFile.objects.filter(charity=charity).values_list("child_id", flat=True)]
    members = Q(model_label="assessments.AssessmentMember")
    if not ids:
        return members if child_files_in_use(charity) else None
    label = "beneficiaries.Beneficiary"
    feedback = "beneficiaries.BeneficiaryFeedback"
    about_a_child = ChangeLog.objects.filter(
        Q(snapshot__beneficiary__in=ids) | Q(changes__beneficiary__new__in=ids),
        charity=charity,
        model_label=feedback,
    )
    return (
        members
        | Q(model_label=label, object_id__in=ids)
        | Q(root_model=label, root_id__in=ids)
        | Q(model_label=feedback, object_id__in=about_a_child.values("object_id"))
    )
