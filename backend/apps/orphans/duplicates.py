"""The duplicate guard: at create and import, a file may already exist for the same child.

Candidates: the same ID number (the orphan file's own or the child's beneficiary record), or the same household with
the same birth date and a similar name. People in the household without a file yet are offered too, so the file is
attached to the existing child instead of a second person. On the create screen also a file the same person opened in
the last minutes for a child with the same birth date and a similar name (`recent_by`): a form sent twice with a new
household each time never shares a household. The user decides; nothing is merged on its own.

The other direction: someone the shield hides the children from adds a person with a hidden child's ID number, by hand,
from a list or from an application. They get the same answer as for an unknown number, and the child's file gets a task
that only the child programme's team reads (`report_second_records`).
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from django.db.models import Value
from django.db.models.functions import Replace, Upper

from apps.beneficiaries.models import Beneficiary
from apps.common.text import fold_ascii, similarity

from . import choices as c
from . import shield, tasks
from .dates import charity_today
from .models import OrphanFile, OrphanIdentity, OrphanTask

NAME_SIMILARITY = 0.5
# How far back a create looks for the same person's entry of the same child (a retried or resubmitted form).
RECENT_WINDOW = timedelta(minutes=15)
# Days until `orphans.task_due` reminds of a second record nobody looked at.
SECOND_RECORD_DAYS = 7
SECOND_RECORD_SOURCE = "second_record"
NOTE_LENGTH = OrphanTask._meta.get_field("note").max_length


def normalize_id(value: str | None) -> str:
    return "".join(ch for ch in (value or "") if ch.isalnum()).upper()


def _without_separators(column: str):
    expression = Upper(column)
    for separator in (" ", "-", ".", "/"):
        expression = Replace(expression, Value(separator), Value(""))
    return expression


def similar_names(a: str, b: str) -> bool:
    left, right = fold_ascii(a or "").strip(), fold_ascii(b or "").strip()
    if not left or not right:
        return False
    if left.split()[0] == right.split()[0]:
        return True
    return similarity(left, right) >= NAME_SIMILARITY


@dataclass
class Candidate:
    beneficiary_id: object
    orphan_id: object | None
    by: list[str] = field(default_factory=list)


def find(
    charity_id,
    *,
    id_number: str = "",
    household_id=None,
    birth_date: date | None = None,
    full_name: str = "",
    exclude_orphan_id=None,
    exclude_beneficiary_id=None,
    recent_by=None,
    now: datetime | None = None,
) -> list[Candidate]:
    found: dict = {}

    def add(beneficiary_id, orphan_id, reason):
        if beneficiary_id == exclude_beneficiary_id or (orphan_id and orphan_id == exclude_orphan_id):
            return
        entry = found.setdefault(beneficiary_id, Candidate(beneficiary_id, orphan_id))
        entry.orphan_id = entry.orphan_id or orphan_id
        if reason not in entry.by:
            entry.by.append(reason)

    wanted = normalize_id(id_number)
    if wanted:
        for orphan_id, child_id in OrphanIdentity.objects.filter(
            orphan__charity_id=charity_id, id_number=wanted
        ).values_list("orphan_id", "orphan__child_id"):
            add(child_id, orphan_id, "id_number")
        # The beneficiary record stores the number as typed ("123 456 789 01", "123-456-789-01"): compare it with the
        # usual separators taken out in the database, then normalized in full here.
        for child_id, number, orphan_id in (
            Beneficiary.objects.filter(charity_id=charity_id)
            .exclude(national_id_number="")
            .annotate(_typed_id=_without_separators("national_id_number"))
            .filter(_typed_id=wanted)
            .values_list("id", "national_id_number", "orphan_file__id")
        ):
            if normalize_id(number) == wanted:
                add(child_id, orphan_id, "id_number")

    if household_id and birth_date and full_name.strip():
        people = Beneficiary.objects.filter(
            charity_id=charity_id, household_id=household_id, date_of_birth=birth_date
        ).values_list("id", "first_name", "last_name", "orphan_file__id")
        for child_id, first, last, orphan_id in people:
            if similar_names(f"{first} {last}", full_name):
                add(child_id, orphan_id, "household_birth_name")

    if recent_by and now and birth_date and full_name.strip():
        recent = OrphanFile.objects.filter(
            charity_id=charity_id,
            created_by_id=recent_by,
            created_at__gte=now - RECENT_WINDOW,
            child__date_of_birth=birth_date,
        ).values_list("id", "child_id", "child__first_name", "child__last_name")
        for orphan_id, child_id, first, last in recent:
            if similar_names(f"{first} {last}", full_name):
                add(child_id, orphan_id, "recent_entry")
    return list(found.values())


def report_second_records(charity, people: list[Beneficiary], *, user=None) -> None:
    """Open a task on the file of every hidden child whose ID number one of these new or changed records carries, with
    the records' codes (inside the caller's transaction). Nothing for a caller who may see the children: they are shown
    the pair themselves. A later record adds its code to the task while it is open."""
    if shield.children_visible():
        return
    codes: dict[str, list[str]] = {}
    for person in people:
        if number := normalize_id(person.national_id_number):
            codes.setdefault(number, []).append(person.code)
    if not codes:
        return
    own = {person.pk for person in people}
    met: dict = {}
    for orphan_id, number in OrphanIdentity.objects.filter(
        orphan__charity_id=charity.pk, id_number__in=codes
    ).values_list("orphan_id", "id_number"):
        met.setdefault(orphan_id, set()).add(number)
    for orphan_id, number in (
        OrphanFile.objects.filter(charity_id=charity.pk)
        .exclude(child__national_id_number="")
        .annotate(_typed_id=_without_separators("child__national_id_number"))
        .filter(_typed_id__in=codes)
        .values_list("id", "_typed_id")
    ):
        met.setdefault(orphan_id, set()).add(number)
    # Locked, so two records written at the same moment share one task and neither loses its code.
    files = OrphanFile.objects.select_for_update(of=("self",)).filter(pk__in=met).exclude(child_id__in=own)
    for orphan in files.select_related("charity", "responsible_worker").order_by("pk"):
        task = tasks.open_task(
            orphan,
            c.TaskKind.DUPLICATE_RECORD,
            source=SECOND_RECORD_SOURCE,
            due_on=charity_today(charity) + timedelta(days=SECOND_RECORD_DAYS),
            user=user,
        )
        listed = [code for code in task.note.split(", ") if code]
        new = [code for number in sorted(met[orphan.pk]) for code in codes[number] if code not in listed]
        note = ", ".join([*listed, *new])
        if len(note) > NOTE_LENGTH:
            note = note[: NOTE_LENGTH + 1].rpartition(",")[0]  # never half a code
        task.note = note
        task.save(update_fields=["note"])
