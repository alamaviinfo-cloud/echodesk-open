"""The workflow, the priority score and the waiting list as the API answers them.

Every service is sync and charity-scoped; `apps.orphans.workflow` holds the rules (four eyes, guarded transitions).
"""

from api.assessments.access import viewer_sync
from api.assessments.services import log_access
from apps.assessments.models import AssessmentAccessLog
from apps.assessments.sensitive import SPECIAL_GROUPS
from apps.orphans import choices as c
from apps.orphans import scoring, workflow
from apps.orphans.codes import settings_for
from apps.orphans.models import OrphanDecision, OrphanFile
from apps.orphans.waiting import MAX_LIMIT, score_of, waiting_list

from .access import OrphanAccess
from .common import charity_today, domain, get_file, not_found

PAGE_MAX = 200


def _person(user) -> dict | None:
    return {"id": user.id, "name": user.full_name} if user is not None else None


def decision_out(decision: OrphanDecision, access: OrphanAccess) -> dict:
    orphan = decision.orphan
    pending = decision.outcome == c.DecisionOutcome.PENDING
    own = decision.prepared_by_id is not None and decision.prepared_by_id == access.user_id
    return {
        "id": decision.id,
        "orphan_id": orphan.id,
        "file_number": orphan.file_number,
        "kind": decision.kind,
        "from_status": decision.from_status,
        "to_status": decision.to_status,
        "reason": decision.reason,
        "note": decision.note,
        "join_waiting_list": decision.join_waiting_list,
        "warnings": decision.warnings,
        "outcome": decision.outcome,
        "prepared_by": _person(decision.prepared_by),
        "prepared_at": decision.prepared_at,
        "decided_by": _person(decision.decided_by),
        "decided_at": decision.decided_at,
        "decision_note": decision.decision_note,
        "decide_by": decision.decide_by,
        "can": {
            # Four eyes: the preparer sees the decision but never the approve button (the server refuses it too).
            "decide": pending and access.full_view and access.has("decide") and not own,
            "cancel": pending and own,
        },
    }


def _decisions(charity):
    return OrphanDecision.objects.filter(charity=charity).select_related("orphan", "prepared_by", "decided_by")


def pending_out(orphan, access: OrphanAccess) -> dict | None:
    found = _decisions(orphan.charity).filter(orphan=orphan, outcome=c.DecisionOutcome.PENDING).first()
    return decision_out(found, access) if found is not None else None


def list_decisions_sync(charity, access: OrphanAccess, *, outcome: str | None, limit: int) -> list[dict]:
    access.require_full()
    rows = _decisions(charity)
    if outcome:
        rows = rows.filter(outcome=outcome)
    return [decision_out(row, access) for row in rows[: max(1, min(limit, PAGE_MAX))]]


def file_decisions_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    return [decision_out(row, access) for row in _decisions(charity).filter(orphan=orphan)]


def _one(charity, access, decision_id) -> dict:
    found = _decisions(charity).filter(pk=decision_id).first()
    if found is None:
        raise not_found("decision")
    return decision_out(found, access)


def submit_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    access.require_full()
    with domain():
        decision = workflow.submit(charity, orphan_id, user, access, note=data.get("note") or "")
    return _one(charity, access, decision.pk)


def propose_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    access.require_full()
    with domain():
        decision = workflow.propose(
            charity, orphan_id, user, access, kind=data["kind"], reason=data.get("reason") or "", note=data["note"]
        )
    return _one(charity, access, decision.pk)


def approve_sync(charity, user, access: OrphanAccess, decision_id, data: dict) -> dict:
    with domain():
        decision = workflow.approve(
            charity,
            decision_id,
            user,
            access,
            to_status=data.get("to_status") or "",
            reason=data.get("reason") or "",
            note=data.get("note") or "",
            join_waiting_list=data.get("join_waiting_list"),
        )
    return _one(charity, access, decision.pk)


def return_sync(charity, user, access: OrphanAccess, decision_id, data: dict) -> dict:
    with domain():
        decision = workflow.return_to_verification(charity, decision_id, user, access, note=data["note"])
    return _one(charity, access, decision.pk)


def decline_sync(charity, user, access: OrphanAccess, decision_id, data: dict) -> dict:
    with domain():
        decision = workflow.decline(charity, decision_id, user, access, note=data["note"])
    return _one(charity, access, decision.pk)


def cancel_sync(charity, user, access: OrphanAccess, decision_id) -> dict:
    with domain():
        decision = workflow.cancel(charity, decision_id, user, access)
    return _one(charity, access, decision.pk)


def mother_remarried_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    access.require_full()
    with domain():
        task = workflow.mother_remarried(charity, orphan_id, user, access, note=data.get("note") or "")
    return {"task_id": task.id, "kind": task.kind, "due_on": task.due_on}


# ── the score ──


def _sees(viewer) -> dict:
    """Which assessment levels the caller sees the values of: the assessments' own permissions (`apps.assessments.sensitive`),
    never an orphan-module one (`orphans.health` is the child's own health record, not the household's answers)."""
    return {
        "file": True,
        # Programme staff need the explanation ; the normal level is not personal.
        "normal": True,
        "sensitive": viewer.sensitive,
        "health": viewer.sees("health"),
        "identity": viewer.sees("identity"),
        # Never in a score; listed so an unknown level hides its value.
        "protection": False,
    }


def explanation_out(explanation: dict, sees: dict) -> dict:
    """The stored explanation for this caller. An answer of a level the caller may not see is left out; its
    criterion then shows `has_hidden: true` and neither `raw` nor `points` (with the fixed point table they would
    give the hidden answers away). One score-level `hidden_points` holds the points of those criteria together."""
    out = {key: value for key, value in explanation.items() if key != "criteria"}
    criteria, hidden_points = [], 0
    for criterion in explanation.get("criteria", []):
        shown = [answer for answer in criterion.get("answers", []) if sees.get(answer.get("level"), False)]
        has_hidden = len(shown) < len(criterion.get("answers", []))
        row = {k: v for k, v in criterion.items() if k != "answers" and not (has_hidden and k in ("raw", "points"))}
        if has_hidden:
            hidden_points += criterion.get("points", 0)
        criteria.append({**row, "answers": shown, "has_hidden": has_hidden})
    out["criteria"] = criteria
    out["hidden_points"] = hidden_points
    return out


def _special_shown(explanation: dict, sees: dict) -> list[str]:
    """The special-category groups of the household assessment whose answers this caller is shown."""
    levels = {
        answer.get("level")
        for criterion in explanation.get("criteria", [])
        for answer in criterion.get("answers", [])
        if answer.get("source") == "assessment"
    }
    return [group for group in SPECIAL_GROUPS if group in levels and sees.get(group, False)]


def score_summary(orphan: OrphanFile, settings, today) -> dict:
    score = score_of(orphan)
    total = scoring.total(orphan, score, settings, today)
    return {
        "total": total,
        "scored": total is not None,
        "waiting_points": scoring.waiting_points(orphan, settings, today) if total is not None else 0,
    }


def score_sync(charity, user, access: OrphanAccess, orphan_id) -> dict:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    settings, today = settings_for(charity), charity_today(charity)
    score = score_of(orphan) or scoring.recompute(orphan, settings=settings, today=today)
    total = scoring.total(orphan, score, settings, today)
    viewer = viewer_sync(user, charity)
    sees = _sees(viewer)
    explanation = score.explanation or {}
    opened = _special_shown(explanation, sees)
    if opened and score.assessment_id:
        # The assessments' rule: every showing of special-category answers is written to its access log (groups, never values).
        log_access(charity, viewer, AssessmentAccessLog.Action.VIEW_SPECIAL, assessment=score.assessment, groups=opened)
    return {
        "orphan_id": orphan.id,
        "file_number": orphan.file_number,
        "scored": total is not None,
        "total": total,
        "base": score.base,
        "waiting_points": scoring.waiting_points(orphan, settings, today) if total is not None else 0,
        "weights": scoring.weights_of(settings),
        "explanation": explanation_out(explanation, sees),
        "computed_at": score.computed_at,
        # The score orders the waiting list; it never accepts or rejects anyone.
        "decides_nothing": True,
    }


# ── the waiting list ──


def waiting_list_sync(charity, access: OrphanAccess, limit: int) -> dict:
    access.require_full()
    items = waiting_list(charity, limit=max(1, min(limit, MAX_LIMIT)))
    return {"items": items, "count": len(items)}
