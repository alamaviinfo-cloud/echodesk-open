"""Workflow, score, waiting list, visits, wellbeing, tasks, needs plan and supervision (`/charities/{id}/orphans/…`).
Included before the file routes: `/orphans/waiting-list`, `/orphans/decisions`, `/orphans/tasks`… must not be read as a
file id.
"""

from datetime import date
from typing import Literal
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response

from api.dependencies import get_charity_from_path, get_current_user, require_permission

from . import monitoring, workflow_api
from .access import OrphanAccess, orphan_access
from .schemas import (
    ApproveIn,
    DecisionNoteIn,
    GoalIn,
    GoalUpdate,
    NoteIn,
    ProposalIn,
    SubmitIn,
    TaskCloseIn,
    VisitIn,
    WellbeingIn,
)

router = APIRouter(prefix="/charities/{charity_id}/orphans", tags=["orphans"])

PROGRAM = Depends(require_permission("orphans.program"))
EDIT = Depends(require_permission("orphans.edit", "orphans.edit_assigned"))
# Preparing (submit, propose, take back): the file's editors and the decide holders.
PREPARE = Depends(require_permission("orphans.edit", "orphans.edit_assigned", "orphans.decide"))
DECIDE = Depends(require_permission("orphans.decide"))

TaskStatus = Literal["open", "done", "cancelled"]
TaskKind = Literal["suspension_decision", "reassessment", "urgent_wellbeing", "complaint_review", "duplicate_record"]
Outcome = Literal["pending", "approved", "declined", "returned", "cancelled"]


def _run(fn, *args, **kwargs):
    return sync_to_async(fn)(*args, **kwargs)


# ── organization-wide ──


@router.get("/waiting-list", dependencies=[PROGRAM])
async def waiting_list(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    limit: int = Query(500, ge=1, le=500),
):
    """Accepted files whose support has not started yet, best first."""
    return await _run(workflow_api.waiting_list_sync, charity, access, limit)


@router.get("/decisions", dependencies=[PROGRAM])
async def list_decisions(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    outcome: Outcome | None = "pending",
    limit: int = Query(100, ge=1, le=200),
):
    return await _run(workflow_api.list_decisions_sync, charity, access, outcome=outcome, limit=limit)


@router.post("/decisions/{decision_id}/approve", dependencies=[DECIDE])
async def approve_decision(
    decision_id: UUID,
    data: ApproveIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """Someone else than the preparer (owners included): 403 `error.orphans.decider_is_preparer` otherwise."""
    return await _run(workflow_api.approve_sync, charity, user, access, decision_id, data.model_dump())


@router.post("/decisions/{decision_id}/return", dependencies=[DECIDE])
async def return_decision(
    decision_id: UUID,
    data: DecisionNoteIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(workflow_api.return_sync, charity, user, access, decision_id, data.model_dump())


@router.post("/decisions/{decision_id}/decline", dependencies=[DECIDE])
async def decline_decision(
    decision_id: UUID,
    data: DecisionNoteIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(workflow_api.decline_sync, charity, user, access, decision_id, data.model_dump())


@router.post("/decisions/{decision_id}/cancel", dependencies=[PREPARE])
async def cancel_decision(
    decision_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(workflow_api.cancel_sync, charity, user, access, decision_id)


@router.get("/supervision", dependencies=[PROGRAM])
async def supervision(
    charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access), mine: bool = False
):
    return await _run(monitoring.supervision_sync, charity, access, mine=mine)


@router.get("/visit-plan", dependencies=[PROGRAM])
async def visit_plan(
    start: date,
    end: date,
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    mine: bool = False,
):
    return await _run(monitoring.visit_plan_sync, charity, access, start, end, mine=mine)


@router.get("/tasks", dependencies=[PROGRAM])
async def list_tasks(
    charity=Depends(get_charity_from_path),
    access: OrphanAccess = Depends(orphan_access),
    task_status: TaskStatus | None = Query("open", alias="status"),
    kind: TaskKind | None = None,
    mine: bool = False,
):
    filters = {"status": task_status, "kind": kind, "mine": mine}
    return await _run(monitoring.list_tasks_sync, charity, access, filters)


@router.get("/goals/review-due", dependencies=[PROGRAM])
async def goals_review_due(charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)):
    return await _run(monitoring.goals_due_sync, charity, access)


# ── one file ──


@router.get("/{orphan_id}/decisions", dependencies=[PROGRAM])
async def file_decisions(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(workflow_api.file_decisions_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/submit", status_code=status.HTTP_201_CREATED, dependencies=[PREPARE])
async def submit_file(
    orphan_id: UUID,
    data: SubmitIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """in_verification → awaiting_decision; 409 `error.orphans.intake_visit_required` without a done intake visit."""
    return await _run(workflow_api.submit_sync, charity, user, access, orphan_id, data.model_dump())


@router.post("/{orphan_id}/proposals", status_code=status.HTTP_201_CREATED, dependencies=[PREPARE])
async def propose_change(
    orphan_id: UUID,
    data: ProposalIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(workflow_api.propose_sync, charity, user, access, orphan_id, data.model_dump())


@router.post("/{orphan_id}/mother-remarried", status_code=status.HTTP_201_CREATED, dependencies=[EDIT])
async def mother_remarried(
    orphan_id: UUID,
    data: NoteIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """Not an exit: a household reassessment task."""
    return await _run(workflow_api.mother_remarried_sync, charity, user, access, orphan_id, data.model_dump())


@router.get("/{orphan_id}/score", dependencies=[PROGRAM])
async def file_score(
    orphan_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(workflow_api.score_sync, charity, user, access, orphan_id)


@router.get("/{orphan_id}/visits", dependencies=[PROGRAM])
async def list_visits(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(monitoring.list_visits_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/visits", status_code=status.HTTP_201_CREATED, dependencies=[EDIT])
async def record_visit(
    orphan_id: UUID,
    data: VisitIn,
    response: Response,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    """201 with the new visit; 200 with the same body for a `client_uuid` already recorded (an offline replay)."""
    body, made_now = await _run(monitoring.record_visit_sync, charity, user, access, orphan_id, data.model_dump())
    if not made_now:
        response.status_code = status.HTTP_200_OK
    return body


@router.get("/{orphan_id}/wellbeing", dependencies=[PROGRAM])
async def list_wellbeing(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(monitoring.list_wellbeing_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/wellbeing", status_code=status.HTTP_201_CREATED, dependencies=[EDIT])
async def record_wellbeing(
    orphan_id: UUID,
    data: WellbeingIn,
    response: Response,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    body, made_now = await _run(monitoring.record_wellbeing_sync, charity, user, access, orphan_id, data.model_dump())
    if not made_now:
        response.status_code = status.HTTP_200_OK
    return body


@router.get("/{orphan_id}/tasks", dependencies=[PROGRAM])
async def file_tasks(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(monitoring.file_tasks_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/tasks/{task_id}/close", dependencies=[PREPARE])
async def close_task(
    orphan_id: UUID,
    task_id: UUID,
    data: TaskCloseIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(monitoring.close_task_sync, charity, user, access, orphan_id, task_id, data.model_dump())


@router.get("/{orphan_id}/goals", dependencies=[PROGRAM])
async def file_goals(
    orphan_id: UUID, charity=Depends(get_charity_from_path), access: OrphanAccess = Depends(orphan_access)
):
    return await _run(monitoring.file_goals_sync, charity, access, orphan_id)


@router.post("/{orphan_id}/goals", status_code=status.HTTP_201_CREATED, dependencies=[EDIT])
async def create_goal(
    orphan_id: UUID,
    data: GoalIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    return await _run(monitoring.create_goal_sync, charity, user, access, orphan_id, data.model_dump())


@router.patch("/{orphan_id}/goals/{goal_id}", dependencies=[EDIT])
async def update_goal(
    orphan_id: UUID,
    goal_id: UUID,
    data: GoalUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    access: OrphanAccess = Depends(orphan_access),
):
    body = data.model_dump(exclude_unset=True)
    return await _run(monitoring.update_goal_sync, charity, user, access, orphan_id, goal_id, body)
