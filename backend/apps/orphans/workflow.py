"""The programme status workflow with four-eyes approvals.

    candidate ──(intake home visit done)──▶ in_verification ──(submit)──▶ awaiting_decision
    awaiting_decision ──(decide: accept)──▶ active        ──(decide: reject)──▶ not_eligible
    awaiting_decision ──(decide: return / preparer cancels)──▶ in_verification
    active ──(suspend)──▶ suspended ──(reinstate)──▶ active
    active | suspended ──(exit)──▶ exited
    exited | not_eligible ──(re-admit)──▶ candidate

The file's status changes only here (`POST …/status` comes here too, PATCH never writes it). Accept,
reject, suspend, reinstate, exit and re-admit are approved by someone holding `orphans.decide` who is NOT the person
who submitted or proposed them (`prepared_by`) — owners included, so a one-person organization cannot decide: on
purpose.

The one exception to four eyes is the table import (`api/orphans/importing.py`): a legacy status (active, suspended,
exited...) records a decision taken before the import, so an importer holding both `orphans.import` and
`orphans.decide` (by default the Owner and Admin roles) keeps it alone. It is traceable and reversible: the batch
names its user, the status log says `imported` with `changed_by`, and the batch rolls back until a file is worked on.
"Awaiting decision" from a sheet still gets a pending decision prepared by the importer, so someone else decides it.

Every service here runs inside one transaction and locks the file row first (then the decision), so two people
deciding at once see each other's result.
"""

from datetime import date, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from . import checklist, classify, protection, tasks
from . import choices as c
from .codes import settings_for
from .dates import charity_today, day_of
from .errors import OrphanError
from .models import OrphanChange, OrphanDecision, OrphanFile, OrphanStatusLog, OrphanVisit

S = c.ProgramStatus
K = c.DecisionKind
OUTCOME = c.DecisionOutcome

# Proposal kind → (statuses it starts from, the status it leads to).
PROPOSALS: dict[str, tuple[tuple[str, ...], str]] = {
    K.SUSPEND: ((S.ACTIVE,), S.SUSPENDED),
    K.REINSTATE: ((S.SUSPENDED,), S.ACTIVE),
    K.EXIT: ((S.ACTIVE, S.SUSPENDED), S.EXITED),
    K.READMIT: ((S.EXITED, S.NOT_ELIGIBLE), S.CANDIDATE),
}
ACCEPT_TARGETS = (S.ACTIVE, S.NOT_ELIGIBLE)
# A suspended file is decided within three months.
SUSPENSION_MONTHS = 3
NOTE_MIN = 3
CLOSED_STATUSES = (S.EXITED, S.NOT_ELIGIBLE)
OPEN_GOALS = (c.GoalStatus.PLANNED, c.GoalStatus.IN_PROGRESS)
REMARRIED_EXIT = "mother_remarried_no_need"
REMARRIED_SOURCE = "mother_remarried"


def _today(orphan) -> date:
    return charity_today(orphan.charity)


def lock_file(charity, orphan_id) -> OrphanFile:
    """The file under a row lock (no join: safe on PostgreSQL), or 404."""
    orphan = OrphanFile.objects.select_for_update().filter(charity=charity, pk=orphan_id).first()
    if orphan is None:
        raise OrphanError("error.orphans.file_not_found", 404)
    return orphan


def pending_decision(orphan) -> OrphanDecision | None:
    return OrphanDecision.objects.filter(orphan=orphan, outcome=OUTCOME.PENDING).first()


# ── checks ──


def check_reason(to_status: str, reason: str, note: str) -> None:
    """A code where the status has a list (`STATUS_REASONS`) — "other" needs words —; otherwise free text."""
    codes = c.STATUS_REASONS.get(to_status)
    if codes:
        if reason not in codes:
            raise OrphanError("error.orphans.reason_required")
        if reason == "other" and len(note.strip()) < NOTE_MIN:
            raise OrphanError("error.orphans.note_required")
        return
    if reason:
        raise OrphanError("error.orphans.reason_not_allowed")
    if len(note.strip()) < NOTE_MIN:
        raise OrphanError("error.orphans.note_required")


def _may_prepare(access, orphan) -> bool:
    return access.may_edit(orphan) or (access.full_view and access.has("decide"))


def _require_decider(access, decision: OrphanDecision, user) -> None:
    if not (access.full_view and access.has("decide")):
        raise OrphanError("error.orphans.decide_forbidden", 403)
    # Four eyes: whoever submitted or proposed it never decides it — owners included.
    if decision.prepared_by_id is not None and decision.prepared_by_id == user.id:
        raise OrphanError("error.orphans.decider_is_preparer", 403)


def has_done_intake_visit(orphan) -> bool:
    return OrphanVisit.objects.filter(orphan=orphan, kind=c.VisitKind.INTAKE, outcome=c.VisitOutcome.DONE).exists()


def warnings_for(orphan, today: date) -> list[str]:
    """What the decider should see (never a block): missing documents or consents, age outside the intake range,
    a class the organization does not take, no household assessment (the score cannot be computed then)."""
    from apps.assessments.models import HouseholdAssessment

    settings = settings_for(orphan.charity)
    out = []
    if not HouseholdAssessment.objects.filter(household_id=orphan.household_id).exists():
        out.append("no_household_assessment")
    if not in_intake_range(orphan, settings, today):
        out.append("age_out_of_intake_range")
    if not classify.class_accepted(orphan.father_status, orphan.mother_status, settings):
        out.append("class_not_accepted")
    if checklist.document_problems(orphan, list(orphan.documents.all()), today):
        out.append("documents_missing")
    images = any(m.kind in c.FACELESS_KINDS for m in orphan.media.all())
    if checklist.missing_consents(orphan, list(orphan.consents.all()), today, has_images=images):
        out.append("consents_missing")
    return out


def in_intake_range(orphan, settings, today: date) -> bool:
    """The age on the intake date (today when none) within the organization's intake ages; unknown age passes."""
    age = classify.age_on(orphan.child.date_of_birth, orphan.intake_date or today)
    return age is None or settings.intake_min_age <= age <= settings.intake_max_age


# ── status changes ──


def _set_status(orphan, to_status: str, *, reason: str, note: str, user, extra=()) -> None:
    before = orphan.status
    orphan.status, orphan.status_reason, orphan.status_note = to_status, reason[:32], note.strip()[:500]
    orphan.status_changed_at = timezone.now()
    orphan.save()
    OrphanStatusLog.objects.create(
        orphan=orphan,
        from_status=before,
        to_status=to_status,
        reason=reason[:32],
        note=note.strip()[:500],
        changed_by=user,
    )
    OrphanChange.objects.create(
        orphan=orphan,
        action="status",
        fields=[{"field": "status", "before": before, "after": to_status}, *extra],
        changed_by=user,
    )


def intake_visit_done(orphan, user) -> bool:
    """The first intake home visit moves a candidate into verification (a fact, not a decision)."""
    if orphan.status != S.CANDIDATE:
        return False
    _set_status(orphan, S.IN_VERIFICATION, reason="intake_visit", note="", user=user)
    return True


def _new_decision(orphan, user, **fields) -> OrphanDecision:
    try:
        with transaction.atomic():
            decision = OrphanDecision.objects.create(
                charity_id=orphan.charity_id, orphan=orphan, from_status=orphan.status, prepared_by=user, **fields
            )
    except IntegrityError:
        # One pending decision per file (the partial unique constraint).
        raise OrphanError("error.orphans.decision_pending", 409) from None
    from apps.autonotify.engine import fire

    fire("orphans.decision_waiting", decision)
    return decision


def submit(charity, orphan_id, user, access, *, note: str = "") -> OrphanDecision:
    """in_verification → awaiting_decision: the file goes before a decider. Blocked without a done intake visit."""
    with transaction.atomic():
        orphan = lock_file(charity, orphan_id)
        if not _may_prepare(access, orphan):
            raise OrphanError("error.orphans.edit_forbidden", 403)
        if orphan.status != S.IN_VERIFICATION:
            raise OrphanError("error.orphans.transition_not_allowed", 409)
        if pending_decision(orphan) is not None:
            raise OrphanError("error.orphans.decision_pending", 409)
        if not has_done_intake_visit(orphan):
            raise OrphanError("error.orphans.intake_visit_required", 409)
        warnings = warnings_for(orphan, _today(orphan))
        decision = _new_decision(orphan, user, kind=K.ACCEPT_OR_REJECT, note=note.strip()[:1000], warnings=warnings)
        _set_status(orphan, S.AWAITING_DECISION, reason="submitted", note=note, user=user)
    return decision


def _check_remarried_exit(orphan) -> None:
    """The mother's remarriage is not an exit by itself: the code may be chosen only after the
    reassessment the latest such task asked for — a household assessment from a new visit after it (the reassessment
    visit `visits.link_reassessment` links), or the household's first assessment. A correction of an older version
    (same visit) does not count."""
    from apps.assessments.models import HouseholdAssessment

    from .models import OrphanTask

    opened = (
        OrphanTask.objects.filter(orphan=orphan, kind=c.TaskKind.REASSESSMENT, source=REMARRIED_SOURCE)
        .order_by("-created_at")
        .values_list("created_at", flat=True)
        .first()
    )
    if opened is None:
        raise OrphanError("error.orphans.reassessment_required", 409)
    later = HouseholdAssessment.objects.filter(household_id=orphan.household_id, created_at__gt=opened)
    reassessed = OrphanVisit.objects.filter(
        orphan=orphan, kind=c.VisitKind.REASSESSMENT, outcome=c.VisitOutcome.DONE, assessment__in=later
    ).exists()
    if not (reassessed or later.filter(version=1).exists()):
        raise OrphanError("error.orphans.reassessment_required", 409)


def propose(charity, orphan_id, user, access, *, kind: str, reason: str = "", note: str = "") -> OrphanDecision:
    """Suspend, reinstate, exit or re-admit: a proposal that someone else holding `orphans.decide` approves."""
    if kind not in PROPOSALS:
        raise OrphanError("error.orphans.invalid_decision_kind")
    starts, to_status = PROPOSALS[kind]
    reason, note = (reason or "").strip(), (note or "").strip()
    check_reason(to_status, reason, note)
    with transaction.atomic():
        orphan = lock_file(charity, orphan_id)
        if not _may_prepare(access, orphan):
            raise OrphanError("error.orphans.edit_forbidden", 403)
        if orphan.status not in starts:
            raise OrphanError("error.orphans.transition_not_allowed", 409)
        if kind == K.EXIT and reason == REMARRIED_EXIT:
            _check_remarried_exit(orphan)
        if pending_decision(orphan) is not None:
            raise OrphanError("error.orphans.decision_pending", 409)
        return _new_decision(orphan, user, kind=kind, to_status=to_status, reason=reason, note=note[:1000])


def _lock_pending(charity, decision_id) -> tuple[OrphanFile, OrphanDecision]:
    """The file, then the decision, both locked (always in this order); 404 / 409 when gone or already decided."""
    found = OrphanDecision.objects.filter(charity=charity, pk=decision_id).values_list("orphan_id", flat=True).first()
    if found is None:
        raise OrphanError("error.orphans.decision_not_found", 404)
    orphan = lock_file(charity, found)
    decision = OrphanDecision.objects.select_for_update().get(pk=decision_id)
    if decision.outcome != OUTCOME.PENDING:
        raise OrphanError("error.orphans.decision_closed", 409)
    if orphan.status != decision.from_status and not (
        decision.kind == K.ACCEPT_OR_REJECT and orphan.status == S.AWAITING_DECISION
    ):
        # The file moved since (another path changed it): the proposal no longer fits.
        raise OrphanError("error.orphans.decision_stale", 409)
    return orphan, decision


def _waiting_list_after(orphan, decision: OrphanDecision, to_status: str, today: date) -> list[dict]:
    """The waiting list after an approved change. Accept puts the file on it unless the decider said no; reject and exit
    take it off; suspend leaves the date (the status keeps the file off the list until it is reinstated)."""
    since = orphan.waiting_since
    if decision.kind == K.ACCEPT_OR_REJECT and to_status == S.ACTIVE:
        orphan.waiting_since = (since or today) if decision.join_waiting_list else None
    elif to_status in CLOSED_STATUSES:
        orphan.waiting_since = None
    elif decision.kind == K.REINSTATE and since:
        orphan.waiting_since = _waiting_since_after_suspension(orphan, since, today)
    if orphan.waiting_since == since:
        return []
    return [
        {
            "field": "waiting_since",
            "before": since.isoformat() if since else None,
            "after": orphan.waiting_since.isoformat() if orphan.waiting_since else None,
        }
    ]


def _waiting_since_after_suspension(orphan, since: date, today: date) -> date:
    """Time spent suspended is not waiting: the waiting start moves forward by the days since the last
    approved suspension (its day where the organization is), never past today."""
    suspended_at = (
        OrphanDecision.objects.filter(orphan=orphan, kind=K.SUSPEND, outcome=OUTCOME.APPROVED, decided_at__isnull=False)
        .order_by("-decided_at")
        .values_list("decided_at", flat=True)
        .first()
    )
    if suspended_at is None:
        return since
    suspended_on = day_of(orphan.charity, suspended_at)
    return min(since + timedelta(days=max((today - suspended_on).days, 0)), today)


def approve(
    charity,
    decision_id,
    user,
    access,
    *,
    to_status: str = "",
    reason: str = "",
    note: str = "",
    join_waiting_list: bool | None = None,
) -> OrphanDecision:
    """Approve: the file takes the decision's status. For a submitted file the decider chooses accept (active) or
    reject (not_eligible) with the reason; a proposal applies its own target and reason."""
    reason, note = (reason or "").strip(), (note or "").strip()
    with transaction.atomic():
        orphan, decision = _lock_pending(charity, decision_id)
        _require_decider(access, decision, user)
        today = _today(orphan)
        if decision.kind == K.ACCEPT_OR_REJECT:
            if to_status not in ACCEPT_TARGETS:
                raise OrphanError("error.orphans.invalid_target")
            check_reason(to_status, reason, note)
            decision.to_status, decision.reason = to_status, reason
            if join_waiting_list is not None:
                decision.join_waiting_list = join_waiting_list
        else:
            to_status, reason = decision.to_status, decision.reason
        extra = _waiting_list_after(orphan, decision, to_status, today)
        decision.outcome, decision.decided_by, decision.decided_at = OUTCOME.APPROVED, user, timezone.now()
        decision.decision_note = note[:1000]
        if decision.kind == K.SUSPEND:
            decision.decide_by = classify.add_months(today, SUSPENSION_MONTHS)
        decision.save()
        _set_status(orphan, to_status, reason=reason, note=note or decision.note, user=user, extra=extra)
        _after_approval(orphan, decision, user)
    return decision


def _after_approval(orphan, decision: OrphanDecision, user) -> None:
    if decision.kind == K.SUSPEND:
        tasks.open_task(
            orphan,
            c.TaskKind.SUSPENSION_DECISION,
            source="suspension",
            due_on=decision.decide_by,
            decision=decision,
            user=user,
        )
    if decision.from_status == S.SUSPENDED:
        tasks.close_open(orphan, c.TaskKind.SUSPENSION_DECISION, user=user, note=decision.kind)
    if orphan.status in CLOSED_STATUSES:
        _close_work(orphan, user, note=decision.kind)
    protection.decision_made(orphan, decision)


def _close_work(orphan, user, *, note: str) -> None:
    """A file that left the programme (exited, not eligible) keeps no open work: its open tasks are cancelled and the
    goals set for this child end as cancelled (the household's own goals stay), so no reminder runs for it."""
    from .models import OrphanGoal

    tasks.close_open(orphan, None, user=user, note=note, status=c.TaskStatus.CANCELLED)
    OrphanGoal.objects.filter(orphan=orphan, status__in=OPEN_GOALS).update(
        status=c.GoalStatus.CANCELLED, updated_at=timezone.now()
    )


def return_to_verification(charity, decision_id, user, access, *, note: str) -> OrphanDecision:
    """A submitted file goes back to verification (something to fix first). The decider's act: four eyes too."""
    note = (note or "").strip()
    if len(note) < NOTE_MIN:
        raise OrphanError("error.orphans.note_required")
    with transaction.atomic():
        orphan, decision = _lock_pending(charity, decision_id)
        if decision.kind != K.ACCEPT_OR_REJECT:
            raise OrphanError("error.orphans.transition_not_allowed", 409)
        _require_decider(access, decision, user)
        decision.outcome, decision.decided_by, decision.decided_at = OUTCOME.RETURNED, user, timezone.now()
        decision.decision_note = note[:1000]
        decision.save()
        _set_status(orphan, S.IN_VERIFICATION, reason="returned", note=note, user=user)
    return decision


def decline(charity, decision_id, user, access, *, note: str) -> OrphanDecision:
    """A proposal (suspend, reinstate, exit, re-admit) is not approved: the file stays as it is."""
    note = (note or "").strip()
    if len(note) < NOTE_MIN:
        raise OrphanError("error.orphans.note_required")
    with transaction.atomic():
        _orphan, decision = _lock_pending(charity, decision_id)
        if decision.kind == K.ACCEPT_OR_REJECT:
            # A submitted file is accepted, rejected or returned; "declined" would leave it in limbo.
            raise OrphanError("error.orphans.transition_not_allowed", 409)
        _require_decider(access, decision, user)
        decision.outcome, decision.decided_by, decision.decided_at = OUTCOME.DECLINED, user, timezone.now()
        decision.decision_note = note[:1000]
        decision.save()
    return decision


def cancel(charity, decision_id, user, access) -> OrphanDecision:
    """The preparer takes it back (a submitted file returns to verification)."""
    with transaction.atomic():
        orphan, decision = _lock_pending(charity, decision_id)
        if decision.prepared_by_id != user.id:
            raise OrphanError("error.orphans.not_preparer", 403)
        decision.outcome, decision.decided_at = OUTCOME.CANCELLED, timezone.now()
        decision.save()
        if decision.kind == K.ACCEPT_OR_REJECT and orphan.status == S.AWAITING_DECISION:
            _set_status(orphan, S.IN_VERIFICATION, reason="withdrawn", note="", user=user)
    return decision


def mother_remarried(charity, orphan_id, user, access, *, note: str = ""):
    """The mother remarried: not an exit — a household reassessment task decides on the need."""
    with transaction.atomic():
        orphan = lock_file(charity, orphan_id)
        if not _may_prepare(access, orphan):
            raise OrphanError("error.orphans.edit_forbidden", 403)
        if orphan.status in (S.EXITED, S.NOT_ELIGIBLE):
            raise OrphanError("error.orphans.transition_not_allowed", 409)
        task = tasks.open_task(
            orphan,
            c.TaskKind.REASSESSMENT,
            source=REMARRIED_SOURCE,
            due_on=classify.add_months(_today(orphan), 1),
            note=note,
            user=user,
        )
        OrphanChange.objects.create(orphan=orphan, action="mother_remarried", fields=[], changed_by=user)
    return task


def request_status(charity, orphan_id, user, access, *, status: str, reason: str = "", note: str = ""):
    """`POST …/status` as a door into the workflow: it never writes a status itself. Answers (decision, kind
    of step): "submitted", "decided" (an approval of the pending decision by someone else), "proposed",
    "returned"."""
    with transaction.atomic():
        orphan = lock_file(charity, orphan_id)
        current = orphan.status
        pending = pending_decision(orphan)
    if status == current:
        raise OrphanError("error.orphans.status_unchanged", 409)
    if current == S.IN_VERIFICATION and status == S.AWAITING_DECISION:
        return submit(charity, orphan_id, user, access, note=note), "submitted"
    if current == S.AWAITING_DECISION and pending is not None and pending.kind == K.ACCEPT_OR_REJECT:
        if status in ACCEPT_TARGETS:
            decision = approve(charity, pending.pk, user, access, to_status=status, reason=reason, note=note)
            return decision, "decided"
        if status == S.IN_VERIFICATION:
            return return_to_verification(charity, pending.pk, user, access, note=note), "returned"
    for kind, (starts, target) in PROPOSALS.items():
        if current in starts and status == target:
            return propose(charity, orphan_id, user, access, kind=kind, reason=reason, note=note), "proposed"
    raise OrphanError("error.orphans.transition_not_allowed", 409)
