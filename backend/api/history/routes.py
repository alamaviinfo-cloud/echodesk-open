"""Change history API: list (whole organization, one record, or my own) and undo."""

from datetime import date
from uuid import UUID

from asgiref.sync import sync_to_async
from django.core.exceptions import ValidationError
from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.dependencies import get_charity_from_path, get_current_user, require_membership
from api.history import access
from api.history.revert import RevertProblem, revert_entry_sync, revert_request_sync
from api.history.schemas import ChangePageOut, RevertIn, RevertOut
from api.history.services import HistoryFilters, list_page_sync
from apps.history.registry import spec_for_label

router = APIRouter(tags=["history"], dependencies=[Depends(require_membership())])


DENIED = "error.auth.permission_denied"


def _ensure_may_list_sync(user, charity, filters: HistoryFilters) -> None:
    denied = HTTPException(status.HTTP_403_FORBIDDEN, DENIED)
    # A kind of record the history does not keep is refused, not answered with an empty list.
    if any(label and spec_for_label(label) is None for label in (filters.root_model, filters.model)):
        raise denied
    if filters.mine or access.sees_all_sync(user, charity):
        return
    if not (filters.root_model and filters.root_id and access.may_view_root_sync(user, charity, filters.root_model)):
        raise denied
    sees = _RECORD_CHECKS.get(filters.root_model)
    if sees is not None and not sees(user, charity, filters.root_model, filters.root_id):
        raise denied


def _exists(rows, pk: str) -> bool:
    try:
        return rows.filter(id=pk).exists()
    except ValidationError:  # not an id
        return False


def _sees_file_sync(user, charity, _model: str, file_id: str) -> bool:
    """A file's history (its name, notes, tags…) only for someone who sees the file in Files: never another module's
    document or a sensitive file kept from them (`api/files/access.py`)."""
    from api.files import access as file_access
    from api.files import services as file_services

    return _exists(file_services.visible_files_sync(file_access.reader_sync(user, charity)), file_id)


def _sees_task_root_sync(user, charity, root_model: str, root_id: str) -> bool:
    """A board's or a task's history only for someone who sees it (`api/tasks/access.py`)."""
    from api.tasks.access import TaskViewer

    viewer = TaskViewer(charity, user)
    return _exists(viewer.boards() if root_model == "tasks.TaskBoard" else viewer.tasks(), root_id)


_RECORD_CHECKS = {
    "files.CharityFile": _sees_file_sync,
    "tasks.Task": _sees_task_root_sync,
    "tasks.TaskBoard": _sees_task_root_sync,
}


@router.get("/charities/{charity_id}/history", response_model=ChangePageOut)
async def list_history(
    root_model: str | None = None,
    root_id: str | None = None,
    model: str | None = None,
    object_id: str | None = None,
    actor_id: UUID | None = None,
    mine: bool = False,
    source: str | None = None,
    module: str | None = None,
    action: str | None = None,
    request_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    q: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    filters = HistoryFilters(
        root_model=root_model,
        root_id=root_id,
        model=model,
        object_id=object_id,
        actor_id=actor_id,
        mine=mine,
        source=source,
        module=module,
        action=action,
        request_id=request_id,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )
    await sync_to_async(_ensure_may_list_sync)(user, charity, filters)
    return await sync_to_async(list_page_sync)(charity, filters, user, limit=limit, offset=offset)


async def _revert(run, *args, user):
    try:
        return await sync_to_async(run)(*args, user)
    except RevertProblem as problem:
        raise HTTPException(problem.status, problem.code) from problem


@router.post("/charities/{charity_id}/history/{entry_id}/revert", response_model=RevertOut)
async def revert_entry(
    entry_id: UUID,
    body: RevertIn | None = None,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    force = bool(body and body.force)
    return await _revert(lambda c, e, u: revert_entry_sync(c, e, u, force=force), charity, entry_id, user=user)


@router.post("/charities/{charity_id}/history/requests/{request_id}/revert", response_model=RevertOut)
async def revert_request(
    request_id: UUID,
    body: RevertIn | None = None,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    force = bool(body and body.force)
    return await _revert(lambda c, r, u: revert_request_sync(c, r, u, force=force), charity, request_id, user=user)
