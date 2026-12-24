"""FastAPI routes for the task module (boards / sections / tasks)."""

from datetime import date
from uuid import UUID

from asgiref.sync import sync_to_async
from django.utils import timezone
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from api.concurrency import ensure_unchanged, if_match_header
from api.dependencies import get_charity_from_path, get_current_user, require_membership, require_permission
from api.ratelimit import RateLimit
from api.uploads import accept
from api.utils import build_media_url
from apps.rbac.services import RBACService
from apps.tasks.models import Notification, Task, TaskAttachment, TaskBoard, TaskComment, TaskLabel

from . import attachments, services
from .schemas import (
    ActivityOut,
    AssigneeIn,
    AssigneeRef,
    AttachmentOut,
    BlockerRef,
    BoardCreate,
    BoardDetail,
    BoardListItem,
    BoardPerson,
    BoardUpdate,
    BulkActionIn,
    BulkActionOut,
    CommentIn,
    CommentOut,
    CompleteIn,
    CustomFieldCreate,
    CustomFieldOut,
    DependencyIn,
    LabelCreate,
    LabelOut,
    MarkReadIn,
    MyTaskCountsOut,
    MyTaskItem,
    MyTasksOut,
    NotificationOut,
    NotificationsOut,
    ReorderSectionsIn,
    ReorderTasksIn,
    SectionCreate,
    SectionOut,
    SectionUpdate,
    TaskCreateIn,
    TaskDetail,
    TaskListItem,
    TaskUpdateIn,
    WatcherIn,
)

COMMENTS_PER_USER = RateLimit("task-comment", limit=20, window_seconds=60)

board_router = APIRouter(prefix="/charities/{charity_id}/task-boards", tags=["tasks"])
task_router = APIRouter(prefix="/charities/{charity_id}/tasks", tags=["tasks"])
label_router = APIRouter(prefix="/charities/{charity_id}/task-labels", tags=["tasks"])
my_router = APIRouter(prefix="/charities/{charity_id}/my-tasks", tags=["tasks"])
# A suspended or removed member keeps no window into the organization through their old notifications.
notification_router = APIRouter(
    prefix="/charities/{charity_id}/notifications", tags=["tasks"], dependencies=[Depends(require_membership())]
)


# ── Serializers ──


def _label_out(label: TaskLabel) -> LabelOut:
    return LabelOut(id=label.id, name=label.name, color=label.color)


def _initials(name: str) -> str:
    return "".join(p[0] for p in name.split()[:2]).upper() or "?"


def _assignee_refs(t: Task) -> list[AssigneeRef]:
    refs = []
    for a in t.assignments.all():
        if a.membership_id and a.membership:
            name = a.membership.user.full_name if a.membership.user else ""
            refs.append(
                AssigneeRef(
                    type="member",
                    membership_id=a.membership_id,
                    name=name,
                    initials=_initials(name),
                )
            )
        elif a.volunteer_id and a.volunteer:
            name = a.volunteer.full_name
            photo = a.volunteer.photo
            refs.append(
                AssigneeRef(
                    type="volunteer",
                    volunteer_id=a.volunteer_id,
                    name=name,
                    initials=_initials(name),
                    avatar_url=build_media_url(photo.url) if photo else "",
                )
            )
    return refs


def _task_list_item(t: Task, comment_count: int) -> TaskListItem:
    subtasks = list(t.subtasks.all())
    return TaskListItem(
        id=t.id,
        board_id=t.board_id,
        section_id=t.section_id,
        parent_id=t.parent_id,
        title=t.title,
        is_completed=t.is_completed,
        priority=t.priority,
        start_date=t.start_date,
        due_date=t.due_date,
        assignees=_assignee_refs(t),
        labels=[_label_out(la) for la in t.labels.all()],
        subtask_count=len(subtasks),
        subtask_done_count=sum(1 for s in subtasks if s.is_completed),
        comment_count=comment_count,
        attachment_count=len(t.attachments.all()),
        blocked_by_count=len(t.dependencies.all()),
        sort_order=t.sort_order,
        created_at=t.created_at,
    )


def _board_counts(board: TaskBoard) -> tuple[int, int]:
    tasks = [t for t in board.tasks.all() if t.parent_id is None]
    done = sum(1 for t in tasks if t.is_completed)
    return len(tasks) - done, done


def _board_list_item(b: TaskBoard) -> BoardListItem:
    open_count, done_count = _board_counts(b)
    return BoardListItem(
        id=b.id,
        name=b.name,
        description=b.description,
        icon=b.icon,
        color=b.color,
        is_archived=b.is_archived,
        open_count=open_count,
        done_count=done_count,
        created_at=b.created_at,
    )


def _board_detail(b: TaskBoard) -> BoardDetail:
    return BoardDetail(
        id=b.id,
        name=b.name,
        description=b.description,
        icon=b.icon,
        color=b.color,
        is_archived=b.is_archived,
        sections=[SectionOut(id=s.id, name=s.name, sort_order=s.sort_order) for s in b.sections.all()],
        custom_fields=[
            CustomFieldOut(
                id=f.id, name=f.name, field_type=f.field_type, options=f.options or [], sort_order=f.sort_order
            )
            for f in b.custom_fields.all()
        ],
        tasks=_task_list_items(list(b.tasks.all())),
        created_at=b.created_at,
    )


def _task_list_items(tasks: list[Task]) -> list[TaskListItem]:
    counts = services.comment_counts_sync(tasks)
    return [_task_list_item(t, counts.get(t.pk, 0)) for t in tasks]


def _comment_out(c: TaskComment) -> CommentOut:
    return CommentOut(id=c.id, author_name=c.author.full_name if c.author else "", body=c.body, created_at=c.created_at)


def _task_detail(t: Task, user) -> TaskDetail:
    return TaskDetail(
        id=t.id,
        charity_id=t.charity_id,
        board_id=t.board_id,
        board_name=t.board.name,
        section_id=t.section_id,
        parent_id=t.parent_id,
        parent_title=t.parent.title if t.parent else "",
        title=t.title,
        description=t.description,
        is_completed=t.is_completed,
        completed_at=t.completed_at,
        completed_by_name=t.completed_by.full_name if t.completed_by else "",
        priority=t.priority,
        recurrence=t.recurrence,
        custom_values=t.custom_values or {},
        start_date=t.start_date,
        due_date=t.due_date,
        assignees=_assignee_refs(t),
        collaborator_membership_ids=[m.id for m in t.collaborators.all()],
        labels=[_label_out(la) for la in t.labels.all()],
        subtasks=_task_list_items(list(t.subtasks.all())),
        blocked_by=[
            BlockerRef(id=d.blocked_by.id, title=d.blocked_by.title, is_completed=d.blocked_by.is_completed)
            for d in t.dependencies.all()
        ],
        blocking=[
            BlockerRef(id=d.task.id, title=d.task.title, is_completed=d.task.is_completed) for d in t.blocking.all()
        ],
        comments=[_comment_out(c) for c in services.comments_sync(t, user)],
        comment_count=services.comment_counts_sync([t]).get(t.pk, 0),
        attachments=[
            AttachmentOut(
                id=a.id,
                name=attachments.file_name(a),
                file_url=attachments.link_url(a),
                uploaded_by_name=a.uploaded_by.full_name if a.uploaded_by else "",
                uploaded_at=a.uploaded_at,
            )
            for a in t.attachments.all()
        ],
        activity=[
            ActivityOut(
                type=a.type,
                actor_name=a.actor.full_name if a.actor else "",
                meta=a.meta or {},
                created_at=a.created_at,
            )
            for a in t.activity.all()
        ],
        created_by_name=t.created_by.full_name if t.created_by else "",
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


async def _answer(task: Task, user) -> TaskDetail:
    """The task as it is after the person's write."""
    task = await services.reload_task(task)
    # Serialization walks lazy relations (activity, collaborators...) — run sync.
    return await sync_to_async(_task_detail)(task, user)


async def _can_touch_task(user, charity, task: Task) -> bool:
    """tasks.manage holders, owners, member assignees and watchers may act."""
    if await sync_to_async(RBACService.is_owner)(user, charity):
        return True
    if await sync_to_async(RBACService.has_permission)(user, charity, "tasks.manage"):
        return True
    is_assignee = await sync_to_async(lambda: task.assignments.filter(membership__user=user).exists())()
    if is_assignee:
        return True
    return await sync_to_async(lambda: task.collaborators.filter(user=user).exists())()


# ── Boards ──


@board_router.get(
    "",
    response_model=list[BoardListItem],
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def list_boards(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    include_archived: bool = False,
):
    boards = await services.list_boards(charity, user, include_archived=include_archived)
    return [await sync_to_async(_board_list_item)(b) for b in boards]


@board_router.post(
    "",
    response_model=BoardDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage_boards"))],
)
async def create_board(
    payload: BoardCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.create_board(charity.id, payload.model_dump(), user)
    board = await services.load_board_detail(charity, board.id, user)
    return await sync_to_async(_board_detail)(board)


@board_router.get(
    "/{board_id}",
    response_model=BoardDetail,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def get_board(board_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    board = await services.load_board_detail(charity, board_id, user)
    return await sync_to_async(_board_detail)(board)


@board_router.patch(
    "/{board_id}",
    response_model=BoardDetail,
    dependencies=[Depends(require_permission("tasks.manage_boards"))],
)
async def update_board(
    board_id: UUID,
    payload: BoardUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.get_board_or_404(charity, board_id, user)
    await services.update_board(board, payload.model_dump(exclude_unset=True))
    board = await services.load_board_detail(charity, board_id, user)
    return await sync_to_async(_board_detail)(board)


@board_router.delete(
    "/{board_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.manage_boards"))],
)
async def delete_board(board_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    board = await services.get_board_or_404(charity, board_id, user)
    await services.delete_board(board)


# ── Sections ──


@board_router.post(
    "/{board_id}/sections",
    response_model=SectionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def create_section(
    board_id: UUID,
    payload: SectionCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.get_board_or_404(charity, board_id, user)
    section = await services.create_section(board, payload.model_dump())
    return SectionOut(id=section.id, name=section.name, sort_order=section.sort_order)


@board_router.patch(
    "/{board_id}/sections/{section_id}",
    response_model=SectionOut,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def update_section(
    board_id: UUID,
    section_id: UUID,
    payload: SectionUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.get_board_or_404(charity, board_id, user)
    section = await services.update_section(board, section_id, payload.model_dump(exclude_unset=True))
    return SectionOut(id=section.id, name=section.name, sort_order=section.sort_order)


@board_router.delete(
    "/{board_id}/sections/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def delete_section(
    board_id: UUID,
    section_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.get_board_or_404(charity, board_id, user)
    await services.delete_section(board, section_id)


@board_router.post(
    "/{board_id}/reorder-sections",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def reorder_sections(
    board_id: UUID,
    payload: ReorderSectionsIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    await services.get_board_or_404(charity, board_id, user)
    await services.reorder_sections(board_id, payload.section_ids)


@board_router.post(
    "/{board_id}/reorder-tasks",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def reorder_tasks(
    board_id: UUID,
    payload: ReorderTasksIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    await services.get_board_or_404(charity, board_id, user)
    await services.reorder_tasks(charity.id, board_id, payload.section_id, payload.task_ids, user)


@board_router.get(
    "/{board_id}/people",
    response_model=list[BoardPerson],
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def board_people(board_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    await services.get_board_or_404(charity, board_id, user)
    rows = await services.board_people(charity.id, board_id)
    out = []
    for p in rows:
        name = p["name"]
        out.append(
            BoardPerson(
                kind=p["kind"],
                membership_id=p["membership_id"],
                volunteer_id=p["volunteer_id"],
                name=name,
                initials="".join(x[0] for x in name.split()[:2]).upper() or "?",
                avatar_url=build_media_url(p["photo"]) if p["photo"] else "",
                open_count=p["open_count"],
                completed_count=p["completed_count"],
            )
        )
    return out


# ── Custom fields ──


@board_router.post(
    "/{board_id}/custom-fields",
    response_model=CustomFieldOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage_boards"))],
)
async def create_custom_field(
    board_id: UUID,
    payload: CustomFieldCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.get_board_or_404(charity, board_id, user)
    field = await services.create_custom_field(board, payload.model_dump())
    return CustomFieldOut(
        id=field.id,
        name=field.name,
        field_type=field.field_type,
        options=field.options or [],
        sort_order=field.sort_order,
    )


@board_router.delete(
    "/{board_id}/custom-fields/{field_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.manage_boards"))],
)
async def delete_custom_field(
    board_id: UUID,
    field_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    board = await services.get_board_or_404(charity, board_id, user)
    await services.delete_custom_field(board, field_id)


@board_router.get(
    "/{board_id}/export.ics",
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def board_ics(board_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    board = await services.load_board_detail(charity, board_id, user)
    tasks = await sync_to_async(lambda: [t for t in board.tasks.all() if t.parent_id is None])()
    ics = await sync_to_async(services.build_ics_sync)(tasks, board.name)
    return StreamingResponse(
        iter([ics]),
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=board-tasks.ics"},
    )


# ── Labels ──


@label_router.get(
    "",
    response_model=list[LabelOut],
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def list_labels(charity=Depends(get_charity_from_path)):
    labels = [la async for la in TaskLabel.objects.filter(charity_id=charity.id)]
    return [_label_out(la) for la in labels]


@label_router.post(
    "",
    response_model=LabelOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage_boards", "tasks.manage"))],
)
async def create_label(payload: LabelCreate, charity=Depends(get_charity_from_path)):
    if await TaskLabel.objects.filter(charity_id=charity.id, name=payload.name).aexists():
        raise HTTPException(status_code=409, detail="error.tasks.label_exists")
    label = await TaskLabel.objects.acreate(charity_id=charity.id, **payload.model_dump())
    return _label_out(label)


@label_router.delete(
    "/{label_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.manage_boards"))],
)
async def delete_label(label_id: UUID, charity=Depends(get_charity_from_path)):
    deleted, _ = await TaskLabel.objects.filter(id=label_id, charity_id=charity.id).adelete()
    if not deleted:
        raise HTTPException(status_code=404, detail="error.tasks.label_not_found")


# ── Tasks ──


@task_router.post(
    "",
    response_model=TaskDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def create_task(
    payload: TaskCreateIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.create_task(charity, payload.model_dump(), user)
    return await _answer(task, user)


@task_router.get(
    "/{task_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def get_task(task_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    task = await services.get_task_or_404(charity, task_id, user)
    return await sync_to_async(_task_detail)(task, user)


@task_router.patch(
    "/{task_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def update_task(
    task_id: UUID,
    payload: TaskUpdateIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    if_match: str | None = Depends(if_match_header),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await ensure_unchanged(Task, task_id, charity.id, if_match)
    await services.update_task(charity.id, task, payload.model_dump(exclude_unset=True), user)
    return await _answer(task, user)


@task_router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("tasks.delete", "tasks.manage"))],
)
async def delete_task(task_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.delete_task(task)


@task_router.post(
    "/{task_id}/complete",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def complete_task(
    task_id: UUID,
    payload: CompleteIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    # Assignees may tick their own tasks even without tasks.manage.
    if not await _can_touch_task(user, charity, task):
        raise HTTPException(status_code=403, detail="error.auth.permission_denied")
    await services.set_completed(task, payload.completed, user)
    return await _answer(task, user)


@task_router.post(
    "/{task_id}/dependencies",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def add_dependency(
    task_id: UUID,
    payload: DependencyIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.add_dependency(charity, task, payload.blocked_by_id, user)
    return await _answer(task, user)


@task_router.delete(
    "/{task_id}/dependencies/{blocked_by_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def remove_dependency(
    task_id: UUID,
    blocked_by_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.remove_dependency(task, blocked_by_id)
    return await _answer(task, user)


# ── Contributor tasks (member/volunteer profile) ──


def _my_task_item(t: Task) -> MyTaskItem:
    return MyTaskItem(
        id=t.id,
        title=t.title,
        is_completed=t.is_completed,
        priority=t.priority,
        due_date=t.due_date,
        board_id=t.board_id,
        board_name=t.board.name,
        labels=[_label_out(la) for la in t.labels.all()],
        created_at=t.created_at,
    )


@task_router.get(
    "/by/{kind}/{target_id}",
    response_model=list[MyTaskItem],
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def contributor_tasks(
    kind: str,
    target_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    include_completed: bool = False,
):
    if kind not in ("member", "volunteer"):
        raise HTTPException(status_code=422, detail="error.tasks.invalid_assignee_kind")
    rows = await services.contributor_tasks(charity, kind, target_id, user, include_completed=include_completed)
    return [await sync_to_async(_my_task_item)(t) for t in rows]


# ── Assignees ──


@task_router.post(
    "/{task_id}/assignees",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def add_assignee(
    task_id: UUID,
    payload: AssigneeIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.add_assignee(charity.id, task, payload.type, payload.id, user)
    return await _answer(task, user)


@task_router.delete(
    "/{task_id}/assignees/{kind}/{target_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def remove_assignee(
    task_id: UUID,
    kind: str,
    target_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    if kind not in ("member", "volunteer"):
        raise HTTPException(status_code=422, detail="error.tasks.invalid_assignee_kind")
    task = await services.get_task_or_404(charity, task_id, user)
    await services.remove_assignee(task, kind, target_id, user)
    return await _answer(task, user)


# ── Watchers ──


@task_router.post(
    "/{task_id}/watchers",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def add_watcher(
    task_id: UUID,
    payload: WatcherIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.add_watcher(task, payload.membership_id)
    return await _answer(task, user)


@task_router.delete(
    "/{task_id}/watchers/{membership_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def remove_watcher(
    task_id: UUID,
    membership_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.remove_watcher(task, membership_id)
    return await _answer(task, user)


# ── Comments ──


@task_router.post(
    "/{task_id}/comments",
    response_model=TaskDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def add_comment(
    task_id: UUID,
    payload: CommentIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    if not await _can_touch_task(user, charity, task):
        raise HTTPException(status_code=403, detail="error.auth.permission_denied")
    await COMMENTS_PER_USER.enforce(str(user.pk))
    await services.add_comment(task, payload.body, user)
    return await _answer(task, user)


@task_router.delete(
    "/{task_id}/comments/{comment_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def delete_comment(
    task_id: UUID,
    comment_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    await services.delete_comment(task, comment_id, user)
    return await _answer(task, user)


# ── Attachments ──


@task_router.post(
    "/{task_id}/attachments",
    response_model=TaskDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def upload_attachment(
    task_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    file: UploadFile = File(...),
):
    upload = await accept(file, attachments.UPLOAD_POLICY)
    task = await services.get_task_or_404(charity, task_id, user)
    await sync_to_async(attachments.create_sync)(task, user, upload)
    await sync_to_async(services.log_activity)(task, "attachment", user, {"name": upload["filename"]})
    return await _answer(task, user)


@task_router.delete(
    "/{task_id}/attachments/{attachment_id}",
    response_model=TaskDetail,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def delete_attachment(
    task_id: UUID,
    attachment_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    deleted, _ = await TaskAttachment.objects.filter(id=attachment_id, task=task).adelete()
    if not deleted:
        raise HTTPException(status_code=404, detail="error.tasks.attachment_not_found")
    return await _answer(task, user)


# ── My tasks ──


@my_router.get(
    "",
    response_model=MyTasksOut,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def my_tasks(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    include_completed: bool = False,
):
    rows, overdue = await services.my_tasks(charity.id, user, include_completed=include_completed)
    results = [_my_task_item(t) for t in rows]
    return MyTasksOut(count=len(results), overdue=overdue, results=results)


# ── Bulk / duplicate ──


@task_router.post(
    "/bulk",
    response_model=BulkActionOut,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def bulk_action(
    payload: BulkActionIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    affected = await services.bulk_action(charity, payload.ids, payload.action, payload.section_id, user)
    return BulkActionOut(affected=affected)


@task_router.post(
    "/{task_id}/duplicate",
    response_model=TaskDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("tasks.manage"))],
)
async def duplicate_task(
    task_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    task = await services.get_task_or_404(charity, task_id, user)
    copy = await services.duplicate_task(task, user)
    return await _answer(copy, user)


# ── Notifications ──


def _notification_out(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        type=n.type,
        actor_name=n.actor.full_name if n.actor else "",
        task_id=n.task_id,
        task_title=n.task.title if n.task else "",
        board_id=n.task.board_id if n.task else None,
        payload=n.payload or {},
        read_at=n.read_at,
        created_at=n.created_at,
    )


@notification_router.get("", response_model=NotificationsOut)
async def list_notifications(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    unread_only: bool = False,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    rows, unread, has_more = await sync_to_async(services.list_notifications_sync)(
        charity, user, unread_only=unread_only, limit=limit, offset=offset
    )
    return NotificationsOut(unread=unread, results=[_notification_out(n) for n in rows], has_more=has_more)


@notification_router.post("/mark-read", response_model=NotificationsOut)
async def mark_notifications_read(
    payload: MarkReadIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    await sync_to_async(services.mark_notifications_read_sync)(charity, user, payload.ids)
    rows, unread, has_more = await sync_to_async(services.list_notifications_sync)(charity, user, unread_only=False)
    return NotificationsOut(unread=unread, results=[_notification_out(n) for n in rows], has_more=has_more)


@my_router.get(
    "/counts",
    response_model=MyTaskCountsOut,
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def my_task_counts(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    today: date | None = Query(None, description="The caller's local date (defaults to the server's)."),
):
    """Cheap badge numbers for the phone tab bar: open, overdue and due-today tasks of the caller."""
    counts = await sync_to_async(services.my_task_counts_sync)(charity.id, user, today or timezone.localdate())
    return MyTaskCountsOut(**counts)


# ── ICS (my tasks) ──


@my_router.get(
    "/export.ics",
    dependencies=[Depends(require_permission("tasks.view"))],
)
async def my_tasks_ics(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    rows, _ = await services.my_tasks(charity.id, user, include_completed=False)
    ics = await sync_to_async(services.build_ics_sync)(rows, "My tasks")
    return StreamingResponse(
        iter([ics]),
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=my-tasks.ics"},
    )
