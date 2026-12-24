"""Home visits and the wellbeing form.

- A done intake or presence visit sets the next visit date: the latest done one + the organization's interval.
  "Could not be made" is recorded with a coded reason and never moves it; a reassessment visit does not move it
  either (it is the household's, on its own yearly rhythm).
- The first done intake visit moves a candidate into verification (`workflow.intake_visit_done`).
- A household reassessment is the assessment's new version: saving one links a reassessment visit to every open
  file of the household (`link_reassessment`, from `apps.orphans.signals`), never a copy of the form.
- A phone replaying its offline queue sends the same `client_uuid` again: the first record answers (idempotent).
- The wellbeing form: six areas 1–4; a 1 opens an urgent task, except a 1 in "protection" alone: that opens only a
  sealed protection draft, and the protection score is shown only to `orphans.protection` holders (everyone else
  reads null). It is never an input of the priority score.
"""

from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction

from . import choices as c
from . import classify, protection, tasks, workflow
from .codes import settings_for
from .dates import charity_today
from .errors import OrphanError
from .models import OrphanChange, OrphanFile, OrphanVisit, OrphanWellbeing

CLOSED = (c.ProgramStatus.EXITED, c.ProgramStatus.NOT_ELIGIBLE)
# The wellbeing area whose value is sealed: only protection officers read it.
PROTECTION_AREA = "protection"
# Health data, read with `orphans.health` only (as `OrphanHealth`); the urgent-wellbeing task still opens on them.
HEALTH_AREAS = ("health", "psychosocial")
MOVES_NEXT_VISIT = (c.VisitKind.INTAKE, c.VisitKind.PRESENCE)
VISIT_FIELDS = (
    "child_seen",
    "same_address",
    "same_caregiver",
    "school_attendance",
    "health_status",
    "support_received",
    "new_needs",
    "note",
    "latitude",
    "longitude",
    "gps_accuracy",
)


def next_visit_after(orphan, settings) -> date | None:
    """The latest done intake / presence visit + the interval; None when there is none (the date set at intake
    stays then)."""
    last = (
        OrphanVisit.objects.filter(orphan=orphan, kind__in=MOVES_NEXT_VISIT, outcome=c.VisitOutcome.DONE)
        .order_by("-visit_date")
        .values_list("visit_date", flat=True)
        .first()
    )
    return classify.add_months(last, settings.visit_interval_months) if last else None


def _replayed(model, charity, client_uuid, orphan_id):
    if client_uuid is None:
        return None
    found = model.objects.filter(charity=charity, client_uuid=client_uuid).first()
    if found is not None and found.orphan_id != orphan_id:
        # The same offline id for another child: a client bug, never silently merged.
        raise OrphanError("error.orphans.client_uuid_conflict", 409)
    return found


def _check_point(data: dict) -> None:
    lat, lng = data.get("latitude"), data.get("longitude")
    if (lat is None) != (lng is None):
        raise OrphanError("error.orphans.invalid_location")
    if lat is not None and not (Decimal(-90) <= Decimal(str(lat)) <= Decimal(90)):
        raise OrphanError("error.orphans.invalid_location")
    if lng is not None and not (Decimal(-180) <= Decimal(str(lng)) <= Decimal(180)):
        raise OrphanError("error.orphans.invalid_location")


def _check_visit(data: dict, today: date) -> None:
    if data["visit_date"] > today:
        raise OrphanError("error.orphans.date_in_future")
    if data["outcome"] == c.VisitOutcome.NOT_POSSIBLE:
        if data.get("not_possible_reason") not in c.VisitNotPossibleReason.values:
            raise OrphanError("error.orphans.reason_required")
        if data["not_possible_reason"] == c.VisitNotPossibleReason.OTHER and len((data.get("note") or "").strip()) < 3:
            raise OrphanError("error.orphans.note_required")
    elif data.get("not_possible_reason"):
        raise OrphanError("error.orphans.reason_not_allowed")
    _check_point(data)


def record_visit(charity, orphan_id, user, access, data: dict) -> tuple[OrphanVisit, bool]:
    """(visit, replayed). Data: kind, outcome, not_possible_reason, visit_date, assessment_id, client_uuid and the
    findings (`VISIT_FIELDS`)."""
    today = charity_today(charity)
    client_uuid = data.get("client_uuid")
    with transaction.atomic():
        orphan = workflow.lock_file(charity, orphan_id)
        if not access.may_edit(orphan):
            raise OrphanError("error.orphans.edit_forbidden", 403)
        found = _replayed(OrphanVisit, charity, client_uuid, orphan.pk)
        if found is not None:
            return found, True
        _check_visit(data, today)
        if orphan.status in CLOSED and data["kind"] != c.VisitKind.PRESENCE:
            raise OrphanError("error.orphans.file_closed", 409)
        assessment = _assessment_of(orphan, data.get("assessment_id"))
        if assessment is not None and data["kind"] != c.VisitKind.REASSESSMENT:
            raise OrphanError("error.orphans.assessment_only_for_reassessment")
        fields = {name: data[name] for name in VISIT_FIELDS if data.get(name) is not None}
        for name in ("new_needs", "note"):
            if name in fields:
                fields[name] = fields[name].strip()
        try:
            with transaction.atomic():
                visit = OrphanVisit.objects.create(
                    charity_id=charity.id,
                    orphan=orphan,
                    kind=data["kind"],
                    outcome=data["outcome"],
                    not_possible_reason=data.get("not_possible_reason") or "",
                    visit_date=data["visit_date"],
                    visited_by=user,
                    assessment=assessment,
                    client_uuid=client_uuid,
                    created_by=user,
                    **fields,
                )
        except IntegrityError:
            # A concurrent replay of the same offline record, or the same assessment linked twice.
            found = _replayed(OrphanVisit, charity, client_uuid, orphan.pk)
            if found is not None:
                return found, True
            raise OrphanError("error.orphans.visit_already_linked", 409) from None
        _after_visit(orphan, visit, user)
    return visit, False


def _assessment_of(orphan, assessment_id):
    if not assessment_id:
        return None
    from apps.assessments.models import HouseholdAssessment

    found = HouseholdAssessment.objects.filter(pk=assessment_id, household_id=orphan.household_id).first()
    if found is None:
        raise OrphanError("error.orphans.assessment_not_found", 404)
    return found


def _after_visit(orphan, visit: OrphanVisit, user) -> None:
    changes = [{"field": f"visit.{visit.kind}", "after": visit.outcome}]
    if visit.outcome == c.VisitOutcome.DONE and visit.kind in MOVES_NEXT_VISIT:
        before = orphan.next_visit_date
        after = next_visit_after(orphan, settings_for(orphan.charity))
        if after is not None and after != before:
            OrphanFile.objects.filter(pk=orphan.pk).update(next_visit_date=after)
            orphan.next_visit_date = after
            changes.append(
                {
                    "field": "next_visit_date",
                    "before": before.isoformat() if before else None,
                    "after": after.isoformat(),
                }
            )
    OrphanChange.objects.create(orphan=orphan, action="visit", fields=changes, changed_by=user)
    if visit.outcome == c.VisitOutcome.DONE and visit.kind == c.VisitKind.INTAKE:
        workflow.intake_visit_done(orphan, user)


def link_reassessment(assessment) -> int:
    """A new household assessment version → a done reassessment visit on every open file of the household, and the
    open reassessment tasks (mother remarried) are done. Runs from the assessment's post_save signal."""
    files = list(
        OrphanFile.objects.filter(household_id=assessment.household_id)
        .exclude(status__in=CLOSED)
        .select_related("child")
    )
    linked = 0
    for orphan in files:
        _, created = OrphanVisit.objects.get_or_create(
            orphan=orphan,
            assessment=assessment,
            defaults={
                "charity_id": orphan.charity_id,
                "kind": c.VisitKind.REASSESSMENT,
                "outcome": c.VisitOutcome.DONE,
                "visit_date": assessment.visit_date or assessment.created_at.date(),
                "visited_by_id": assessment.collector_id,
                "created_by_id": assessment.collector_id,
            },
        )
        linked += int(created)
        tasks.close_open(orphan, c.TaskKind.REASSESSMENT, note="assessment")
    return linked


def assessment_has_done_visit(assessment_id) -> bool:
    """Whether a done visit links to this household assessment version. Such a version is not deleted: the visit
    counts as made, and deleting what it was would leave it `done` with nothing behind it."""
    return OrphanVisit.objects.filter(assessment_id=assessment_id, outcome=c.VisitOutcome.DONE).exists()


def reassessment_due(orphan, settings, today: date, latest_visit_date: date | None) -> bool:
    """The household's latest assessment is older than the interval (or there is none on an active file)."""
    if orphan.status in CLOSED:
        return False
    if latest_visit_date is None:
        return orphan.status == c.ProgramStatus.ACTIVE
    return classify.add_months(latest_visit_date, settings.reassessment_interval_months) <= today


# ── the wellbeing form ──


def record_wellbeing(charity, orphan_id, user, access, data: dict) -> tuple[OrphanWellbeing, bool]:
    today = charity_today(charity)
    client_uuid = data.get("client_uuid")
    for area in c.WELLBEING_AREAS:
        if data.get(area) not in (1, 2, 3, 4):
            raise OrphanError("error.orphans.invalid_wellbeing")
    if data["assessed_on"] > today:
        raise OrphanError("error.orphans.date_in_future")
    with transaction.atomic():
        orphan = workflow.lock_file(charity, orphan_id)
        if not access.may_edit(orphan):
            raise OrphanError("error.orphans.edit_forbidden", 403)
        found = _replayed(OrphanWellbeing, charity, client_uuid, orphan.pk)
        if found is not None:
            return found, True
        visit = None
        if data.get("visit_id"):
            visit = OrphanVisit.objects.filter(orphan=orphan, pk=data["visit_id"]).first()
            if visit is None:
                raise OrphanError("error.orphans.visit_not_found", 404)
        try:
            with transaction.atomic():
                row = OrphanWellbeing.objects.create(
                    charity_id=charity.id,
                    orphan=orphan,
                    visit=visit,
                    assessed_on=data["assessed_on"],
                    note=(data.get("note") or "").strip(),
                    client_uuid=client_uuid,
                    recorded_by=user,
                    **{area: data[area] for area in c.WELLBEING_AREAS},
                )
        except IntegrityError:
            found = _replayed(OrphanWellbeing, charity, client_uuid, orphan.pk)
            if found is not None:
                return found, True
            raise
        OrphanChange.objects.create(
            orphan=orphan, action="wellbeing", fields=[{"field": "wellbeing", "after": "recorded"}], changed_by=user
        )
        # A protection 1 alone opens no generic task: the sealed draft below is its follow-up, and a task (with its
        # immediate notice to the team) would tell the programme team what only protection officers may know.
        if urgent_areas(row, protection=False):
            tasks.open_task(
                orphan,
                c.TaskKind.URGENT_WELLBEING,
                source="wellbeing",
                due_on=today,
                wellbeing=row,
                user=user,
            )
        if row.protection == c.WELLBEING_URGENT:
            # Sealed: the officers get a neutral notice; the form shows nothing of it.
            protection.open_draft(
                charity.id, orphan.household_id, source=c.ConcernSource.WELLBEING, orphan=orphan, user=user
            )
    return row, False


def urgent_areas(row: OrphanWellbeing, *, protection: bool, health: bool = True) -> list[str]:
    """The areas scored 1; the protection area only for `protection=True` (an `orphans.protection` holder), the
    health areas only for `health=True` (an `orphans.health` holder)."""
    return [
        area
        for area in c.WELLBEING_AREAS
        if getattr(row, area) == c.WELLBEING_URGENT
        and (protection or area != PROTECTION_AREA)
        and (health or area not in HEALTH_AREAS)
    ]
