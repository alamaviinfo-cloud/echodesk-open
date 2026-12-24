"""Business logic for the task module API."""

from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import Count, Q
from fastapi import HTTPException

from api.common_schemas import model_update_fields
from apps.common import ics
from apps.tasks import visibility
from apps.tasks.models import (
    Notification,
    Task,
    TaskActivity,
    TaskAssignment,
    TaskBoard,
    TaskComment,
    TaskCustomField,
    TaskDependency,
    TaskLabel,
    TaskSection,
)
from apps.tenants.models import Membership
from apps.volunteers import services as volunteer_services
from apps.volunteers.models import Volunteer

from .access import BOARD_NOT_FOUND, TASK_NOT_FOUND, TaskViewer


def _now() -> datetime:
    return datetime.now(timezone.utc)


def log_activity(task: Task, type_: str, actor, meta: dict | None = None):
    TaskActivity.objects.create(task=task, type=type_, actor=actor, meta=meta or {})


# ── Boards ──
#
# What serves or changes a board or a task for a person takes that person (`user`) and goes through `TaskViewer`: what
# they may not see does not exist (404, no row, no count). `_create_task_sync` and the other `_…_sync` writers check
# nothing about the person.


def _list_boards_sync(charity, user, *, include_archived: bool):
    qs = TaskViewer(charity, user).boards().prefetch_related("tasks")
    if not include_archived:
        qs = qs.filter(is_archived=False)
    return list(qs)


async def list_boards(charity, user, *, include_archived: bool = False):
    return await sync_to_async(_list_boards_sync)(charity, user, include_archived=include_archived)


async def get_board_or_404(charity, board_id: UUID, user) -> TaskBoard:
    return await sync_to_async(TaskViewer(charity, user).board_or_404)(board_id)


def _load_board_detail_sync(charity, board_id: UUID, user) -> TaskBoard | None:
    return (
        TaskViewer(charity, user)
        .boards()
        .prefetch_related(
            "sections",
            "custom_fields",
            "tasks__assignments__membership__user",
            "tasks__assignments__volunteer",
            "tasks__labels",
            "tasks__subtasks",
            "tasks__attachments",
            "tasks__dependencies",
        )
        .filter(id=board_id)
        .first()
    )


async def load_board_detail(charity, board_id: UUID, user) -> TaskBoard:
    board = await sync_to_async(_load_board_detail_sync)(charity, board_id, user)
    if not board:
        raise HTTPException(status_code=404, detail=BOARD_NOT_FOUND)
    return board


async def create_board(charity_id: UUID, data: dict, user) -> TaskBoard:
    return await TaskBoard.objects.acreate(charity_id=charity_id, created_by=user, **data)


async def update_board(board: TaskBoard, data: dict) -> TaskBoard:
    for field, value in data.items():
        setattr(board, field, value)
    await board.asave()
    return board


async def delete_board(board: TaskBoard):
    await board.adelete()


# ── Sections ──


async def create_section(board: TaskBoard, data: dict) -> TaskSection:
    return await TaskSection.objects.acreate(board=board, **data)


async def update_section(board: TaskBoard, section_id: UUID, data: dict) -> TaskSection:
    section = await TaskSection.objects.filter(id=section_id, board=board).afirst()
    if not section:
        raise HTTPException(status_code=404, detail="error.tasks.section_not_found")
    for field, value in data.items():
        setattr(section, field, value)
    await section.asave()
    return section


async def delete_section(board: TaskBoard, section_id: UUID):
    section = await TaskSection.objects.filter(id=section_id, board=board).afirst()
    if not section:
        raise HTTPException(status_code=404, detail="error.tasks.section_not_found")
    # Tasks survive — they fall back to "no section".
    await Task.objects.filter(section=section).aupdate(section=None)
    await section.adelete()


# ── Tasks ──


def _with_relations(tasks):
    return tasks.select_related("board", "section", "parent", "completed_by", "created_by").prefetch_related(
        "labels",
        "subtasks",
        "subtasks__assignments__membership__user",
        "subtasks__assignments__volunteer",
        "attachments",
        "dependencies__blocked_by",
        "blocking__task",
        "collaborators",
        "assignments__membership__user",
        "assignments__volunteer",
    )


def get_task_sync(charity, task_id: UUID, user) -> Task:
    task = _with_relations(TaskViewer(charity, user).tasks()).filter(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=TASK_NOT_FOUND)
    return task


async def get_task_or_404(charity, task_id: UUID, user) -> Task:
    return await sync_to_async(get_task_sync)(charity, task_id, user)


async def reload_task(task: Task) -> Task:
    """The task again after a write the person was let through to: the answer to their own act, even when the act took
    the task from them (they took themselves off it)."""
    fresh = await sync_to_async(_with_relations(Task.objects.filter(charity_id=task.charity_id, id=task.id)).first)()
    if not fresh:
        raise HTTPException(status_code=404, detail=TASK_NOT_FOUND)
    return fresh


def _resolve_labels_sync(charity_id: UUID, label_ids: list[UUID]) -> list[TaskLabel]:
    labels = list(TaskLabel.objects.filter(charity_id=charity_id, id__in=label_ids))
    if len(labels) != len(set(label_ids)):
        raise HTTPException(status_code=404, detail="error.tasks.label_not_found")
    return labels


# ── Assignees (members + volunteers) ──


@transaction.atomic
def _set_assignees_sync(task: Task, charity_id: UUID, member_ids, volunteer_ids, user):
    """Create assignment rows for the given members + volunteers (skips dupes) and tell the new members.
    Volunteers have no login: whoever assigned them tells them."""
    created_members = []
    for mid in member_ids or []:
        if not Membership.objects.filter(id=mid, charity_id=charity_id).exists():
            raise HTTPException(status_code=404, detail="error.tasks.assignee_not_found")
        _, created = TaskAssignment.objects.get_or_create(task=task, membership_id=mid, defaults={"assigned_by": user})
        if created:
            created_members.append(mid)
    for vid in volunteer_ids or []:
        if not Volunteer.objects.filter(id=vid, charity_id=charity_id, is_deleted=False).exists():
            raise HTTPException(status_code=404, detail="error.tasks.assignee_not_found")
        TaskAssignment.objects.get_or_create(task=task, volunteer_id=vid, defaults={"assigned_by": user})
    if created_members or volunteer_ids:
        log_activity(task, TaskActivity.Type.ASSIGNED, user)
    if created_members:
        users = [m.user for m in Membership.objects.filter(id__in=created_members).select_related("user")]
        _notify(charity_id, users, user, Notification.Type.TASK_ASSIGNED, task, {"title": task.title})


async def add_assignee(charity_id: UUID, task: Task, kind: str, target_id: UUID, user) -> None:
    member_ids = [target_id] if kind == "member" else []
    volunteer_ids = [target_id] if kind == "volunteer" else []
    await sync_to_async(_set_assignees_sync)(task, charity_id, member_ids, volunteer_ids, user)


@transaction.atomic
def _remove_assignee_sync(task: Task, kind: str, target_id: UUID, user) -> None:
    field = "membership_id" if kind == "member" else "volunteer_id"
    deleted, _ = TaskAssignment.objects.filter(task=task, **{field: target_id}).delete()
    if not deleted:
        raise HTTPException(status_code=404, detail="error.tasks.assignee_not_found")
    log_activity(task, TaskActivity.Type.UNASSIGNED, user)


async def remove_assignee(task: Task, kind: str, target_id: UUID, user) -> None:
    await sync_to_async(_remove_assignee_sync)(task, kind, target_id, user)


# ── Watchers (members who hear about the task without being responsible) ──


def _add_watcher_sync(task: Task, membership_id: UUID) -> None:
    membership = Membership.objects.filter(
        id=membership_id, charity_id=task.charity_id, status=Membership.Status.ACTIVE
    ).first()
    if membership is None:
        raise HTTPException(status_code=404, detail="error.tasks.watcher_not_found")
    task.collaborators.add(membership)


async def add_watcher(task: Task, membership_id: UUID) -> None:
    await sync_to_async(_add_watcher_sync)(task, membership_id)


def _remove_watcher_sync(task: Task, membership_id: UUID) -> None:
    membership = task.collaborators.filter(id=membership_id).first()
    if membership is None:
        raise HTTPException(status_code=404, detail="error.tasks.watcher_not_found")
    task.collaborators.remove(membership)


async def remove_watcher(task: Task, membership_id: UUID) -> None:
    await sync_to_async(_remove_watcher_sync)(task, membership_id)


def _create_task_sync(charity_id: UUID, data: dict, user) -> Task:
    board = TaskBoard.objects.filter(charity_id=charity_id, id=data.pop("board_id")).first()
    if not board:
        raise HTTPException(status_code=404, detail=BOARD_NOT_FOUND)

    section_id = data.pop("section_id", None)
    if section_id and not TaskSection.objects.filter(id=section_id, board=board).exists():
        raise HTTPException(status_code=404, detail="error.tasks.section_not_found")

    parent_id = data.pop("parent_id", None)
    if parent_id:
        parent = Task.objects.filter(id=parent_id, board=board).first()
        if not parent:
            raise HTTPException(status_code=404, detail=TASK_NOT_FOUND)
        if parent.parent_id:
            raise HTTPException(status_code=422, detail="error.tasks.subtask_depth")

    label_ids = data.pop("label_ids", [])
    member_ids = data.pop("member_assignee_ids", [])
    volunteer_ids = data.pop("volunteer_assignee_ids", [])

    with transaction.atomic():
        task = Task.objects.create(
            charity_id=charity_id,
            board=board,
            section_id=section_id,
            parent_id=parent_id,
            created_by=user,
            **data,
        )
        if label_ids:
            task.labels.set(_resolve_labels_sync(charity_id, label_ids))
        log_activity(task, TaskActivity.Type.CREATED, user)
        if member_ids or volunteer_ids:
            _set_assignees_sync(task, charity_id, member_ids, volunteer_ids, user)
    return task


def _create_task_for_sync(charity, data: dict, user) -> Task:
    """`_create_task_sync` on a board the person picked: one they do not see is a missing board."""
    TaskViewer(charity, user).board_or_404(data["board_id"])
    return _create_task_sync(charity.id, data, user)


async def create_task(charity, data: dict, user) -> Task:
    return await sync_to_async(_create_task_for_sync)(charity, data, user)


@transaction.atomic
def _update_task_sync(charity_id: UUID, task: Task, data: dict, user) -> Task:
    if "section_id" in data:
        section_id = data["section_id"]
        if section_id and not TaskSection.objects.filter(id=section_id, board_id=task.board_id).exists():
            raise HTTPException(status_code=404, detail="error.tasks.section_not_found")
        if section_id != task.section_id:
            log_activity(task, TaskActivity.Type.MOVED, user)
        data["section_id"] = section_id

    if "label_ids" in data:
        labels = _resolve_labels_sync(charity_id, data.pop("label_ids"))
        task.labels.set(labels)

    if "custom_values" in data:
        data["custom_values"] = validate_custom_values_sync(task.board_id, data["custom_values"] or {})

    if "due_date" in data and data["due_date"] != task.due_date:
        log_activity(
            task, TaskActivity.Type.DUE_DATE, user, {"due_date": str(data["due_date"]) if data["due_date"] else None}
        )

    for field, value in data.items():
        setattr(task, field, value)
    task.save(update_fields=model_update_fields(Task, data.keys()))
    return task


async def update_task(charity_id: UUID, task: Task, data: dict, user) -> Task:
    return await sync_to_async(_update_task_sync)(charity_id, task, data, user)


@transaction.atomic
def _set_completed_sync(task: Task, completed: bool, user) -> Task:
    # Locked: two people completing a recurring task at once open one next occurrence, not two.
    task = Task.objects.select_for_update().get(pk=task.pk, charity_id=task.charity_id)
    if task.is_completed == completed:
        return task
    task.is_completed = completed
    task.completed_at = _now() if completed else None
    task.completed_by = user if completed else None
    task.save(update_fields=["is_completed", "completed_at", "completed_by", "updated_at"])
    if not completed:
        log_activity(task, TaskActivity.Type.REOPENED, user)
        return task
    log_activity(task, TaskActivity.Type.COMPLETED, user)
    # Recurring top-level tasks spawn their next occurrence on completion.
    if task.recurrence != Task.Recurrence.NONE and task.parent_id is None:
        _spawn_next_occurrence_sync(task, user)
    # A volunteer's completed task is what keeps their status active.
    for assignment in task.assignments.filter(volunteer__isnull=False).select_related("volunteer"):
        volunteer_services.mark_task_activity(assignment.volunteer)
    _notify_watchers(task, user, Notification.Type.TASK_COMPLETED)
    return task


async def set_completed(task: Task, completed: bool, user) -> Task:
    return await sync_to_async(_set_completed_sync)(task, completed, user)


async def delete_task(task: Task):
    await task.adelete()


# ── Dependencies ──


async def add_dependency(charity, task: Task, blocked_by_id: UUID, user) -> None:
    if blocked_by_id == task.id:
        raise HTTPException(status_code=422, detail="error.tasks.self_dependency")
    blocker = await sync_to_async(TaskViewer(charity, user).task_or_404)(blocked_by_id)
    _, created = await TaskDependency.objects.aget_or_create(task=task, blocked_by=blocker)
    if created:
        await sync_to_async(log_activity)(task, TaskActivity.Type.DEPENDENCY, user, {"blocked_by": str(blocked_by_id)})


async def remove_dependency(task: Task, blocked_by_id: UUID):
    deleted, _ = await TaskDependency.objects.filter(task=task, blocked_by_id=blocked_by_id).adelete()
    if not deleted:
        raise HTTPException(status_code=404, detail="error.tasks.dependency_not_found")


# ── Comments ──
#
# Read by whoever reads the task (`visibility.may_read`), written by those who may act on it (`_can_touch_task` in the
# routes). The watchers get a bell that names the task, never the comment's words.


def comments_sync(task: Task, user) -> list[TaskComment]:
    if not visibility.may_read(task.charity, user):
        return []
    return list(task.comments.select_related("author"))


def comment_counts_sync(tasks: list[Task]) -> dict:
    rows = TaskComment.objects.filter(task__in=tasks).values_list("task_id").annotate(n=Count("id")).order_by()
    return dict(rows)


@transaction.atomic
def _add_comment_sync(task: Task, body: str, user) -> TaskComment:
    comment = TaskComment.objects.create(task=task, author=user, body=body)
    log_activity(task, TaskActivity.Type.COMMENTED, user)
    _notify_watchers(task, user, Notification.Type.TASK_COMMENTED)
    return comment


async def add_comment(task: Task, body: str, user) -> TaskComment:
    return await sync_to_async(_add_comment_sync)(task, body, user)


async def delete_comment(task: Task, comment_id: UUID, user):
    comment = await TaskComment.objects.filter(id=comment_id, task=task).afirst()
    if comment is None:
        raise HTTPException(status_code=404, detail="error.tasks.comment_not_found")
    if comment.author_id != user.id and not user.is_superuser:
        raise HTTPException(status_code=403, detail="error.tasks.not_comment_author")
    await comment.adelete()


# ── My tasks ──


def _my_tasks_sync(charity_id: UUID, user, *, include_completed: bool):
    qs = (
        Task.objects.filter(
            charity_id=charity_id,
        )
        .filter(Q(assignments__membership__user=user) | Q(collaborators__user=user))
        .select_related("board")
        .prefetch_related("labels")
        .distinct()
        .order_by("is_completed", "due_date", "-created_at")
    )
    if not include_completed:
        qs = qs.filter(is_completed=False)
    rows = list(qs[:200])
    today = _now().date()
    overdue = sum(1 for t in rows if t.due_date and not t.is_completed and t.due_date < today)
    return rows, overdue


async def my_tasks(charity_id: UUID, user, *, include_completed: bool = False):
    return await sync_to_async(_my_tasks_sync)(charity_id, user, include_completed=include_completed)


def my_task_counts_sync(charity_id: UUID, user, today) -> dict:
    """Counts of the caller's open tasks (same rows as `my_tasks`, uncapped): open, overdue, due today."""
    mine = (
        Task.objects.filter(charity_id=charity_id, is_completed=False)
        .filter(Q(assignments__membership__user=user) | Q(collaborators__user=user))
        .values("id")
    )
    return Task.objects.filter(id__in=mine).aggregate(
        open=Count("id"),
        overdue=Count("id", filter=Q(due_date__lt=today)),
        today=Count("id", filter=Q(due_date=today)),
    )


def _contributor_tasks_sync(charity, kind: str, target_id: UUID, user, *, include_completed: bool):
    """Someone's tasks on their profile, the ones the caller sees too."""
    field = "assignments__membership_id" if kind == "member" else "assignments__volunteer_id"
    qs = (
        TaskViewer(charity, user)
        .tasks()
        .filter(**{field: target_id})
        .select_related("board")
        .prefetch_related("labels")
        .distinct()
        .order_by("is_completed", "due_date", "-created_at")
    )
    if not include_completed:
        qs = qs.filter(is_completed=False)
    return list(qs[:200])


async def contributor_tasks(charity, kind: str, target_id: UUID, user, *, include_completed: bool = False):
    return await sync_to_async(_contributor_tasks_sync)(
        charity, kind, target_id, user, include_completed=include_completed
    )


# ── Notifications ──


def _notify(charity_id: UUID, recipients, actor, type_: str, task: Task | None, payload: dict | None = None):
    """Create in-app notifications, skipping the actor and duplicates."""
    seen = set()
    rows = []
    for user in recipients:
        if not user or (actor and user.id == actor.id) or user.id in seen:
            continue
        seen.add(user.id)
        rows.append(
            Notification(
                charity_id=charity_id,
                recipient=user,
                actor=actor,
                type=type_,
                task=task,
                payload=payload or {},
            )
        )
    Notification.objects.bulk_create(rows)


def _notify_watchers(task: Task, actor, type_: str) -> None:
    """Tell the people who care about a task: member assignees, the creator and the watchers, those who may still
    see it. Volunteers have no login account, so there is no bell for them."""
    users = [
        a.membership.user for a in task.assignments.filter(membership__isnull=False).select_related("membership__user")
    ]
    users += [task.created_by, *(m.user for m in task.collaborators.select_related("user"))]
    others = {user.pk: user for user in users if user and user != actor}
    told = visibility.who_sees(task, others.values())
    if type_ == Notification.Type.TASK_COMMENTED:
        told = [user for user in told if visibility.may_read(task.charity, user)]
    _notify(task.charity_id, told, actor, type_, task, {"title": task.title})


def unread_notification_count_sync(charity, user) -> int:
    """The bell's badge: the caller's unread notifications in one organization."""
    unread = Notification.objects.filter(charity=charity, recipient=user, read_at__isnull=True)
    return TaskViewer(charity, user).bells(unread).count()


def list_notifications_sync(charity, user, *, unread_only: bool, limit: int = 50, offset: int = 0):
    """One page of the caller's notifications (newest first), the unread total and whether older rows follow."""
    mine = TaskViewer(charity, user).bells(Notification.objects.filter(charity=charity, recipient=user))
    qs = mine.select_related("actor", "task").order_by("-created_at", "-id")
    if unread_only:
        qs = qs.filter(read_at__isnull=True)
    rows = list(qs[offset : offset + limit + 1])
    return rows[:limit], unread_notification_count_sync(charity, user), len(rows) > limit


def mark_notifications_read_sync(charity, user, ids: list[UUID] | None) -> int:
    unread = Notification.objects.filter(charity=charity, recipient=user, read_at__isnull=True)
    if ids:
        unread = unread.filter(id__in=ids)
    return unread.update(read_at=_now())


# ── Recurrence ──

RECURRENCE_DAYS = {"daily": 1, "weekly": 7}


def _next_due(due: date | None, recurrence: str) -> date:
    base = due or _now().date()
    if recurrence == "monthly":
        month = base.month % 12 + 1
        year = base.year + (1 if base.month == 12 else 0)
        day = min(base.day, 28)
        return date(year, month, day)
    return base + timedelta(days=RECURRENCE_DAYS[recurrence])


def _spawn_next_occurrence_sync(task: Task, user) -> Task:
    nxt = Task.objects.create(
        charity_id=task.charity_id,
        board_id=task.board_id,
        section_id=task.section_id,
        parent_id=task.parent_id,
        title=task.title,
        description=task.description,
        priority=task.priority,
        recurrence=task.recurrence,
        custom_values=task.custom_values,
        start_date=None,
        due_date=_next_due(task.due_date, task.recurrence),
        sort_order=task.sort_order,
        created_by=user,
    )
    nxt.labels.set(task.labels.all())
    # Assignees carry on to the next occurrence; they were told when first assigned, so no new bell.
    TaskAssignment.objects.bulk_create(
        TaskAssignment(task=nxt, membership_id=a.membership_id, volunteer_id=a.volunteer_id, assigned_by=user)
        for a in task.assignments.all()
    )
    log_activity(nxt, TaskActivity.Type.CREATED, user, {"recurred_from": str(task.id)})
    return nxt


# ── Custom fields ──


def validate_custom_values_sync(task_board_id: UUID, values: dict) -> dict:
    fields = {str(f.id): f for f in TaskCustomField.objects.filter(board_id=task_board_id)}
    cleaned = {}
    for key, value in values.items():
        field = fields.get(str(key))
        if not field:
            raise HTTPException(status_code=404, detail="error.tasks.custom_field_not_found")
        if value in (None, ""):
            continue
        if field.field_type == "select" and value not in (field.options or []):
            raise HTTPException(status_code=422, detail="error.tasks.invalid_custom_value")
        cleaned[str(key)] = value
    return cleaned


async def create_custom_field(board: TaskBoard, data: dict) -> TaskCustomField:
    if await TaskCustomField.objects.filter(board=board, name=data["name"]).aexists():
        raise HTTPException(status_code=409, detail="error.tasks.custom_field_exists")
    return await TaskCustomField.objects.acreate(board=board, **data)


async def delete_custom_field(board: TaskBoard, field_id: UUID):
    deleted, _ = await TaskCustomField.objects.filter(id=field_id, board=board).adelete()
    if not deleted:
        raise HTTPException(status_code=404, detail="error.tasks.custom_field_not_found")


# ── Bulk operations ──


def _bulk_sync(charity, ids: list[UUID], action: str, section_id, user) -> int:
    # A task the person does not see is passed over like an id that does not exist.
    tasks = list(TaskViewer(charity, user).tasks().filter(id__in=ids))
    count = 0
    for task in tasks:
        if action == "complete" and not task.is_completed:
            _set_completed_sync(task, True, user)
        elif action == "reopen" and task.is_completed:
            _set_completed_sync(task, False, user)
        elif action == "delete":
            task.delete()
        elif action == "move":
            if section_id and not TaskSection.objects.filter(id=section_id, board_id=task.board_id).exists():
                continue
            task.section_id = section_id
            task.save(update_fields=["section_id", "updated_at"])
        else:
            continue
        count += 1
    return count


async def bulk_action(charity, ids: list[UUID], action: str, section_id, user) -> int:
    return await sync_to_async(_bulk_sync)(charity, ids, action, section_id, user)


# ── Duplicate ──


def _duplicate_task_sync(task: Task, user) -> Task:
    with transaction.atomic():
        copy = Task.objects.create(
            charity_id=task.charity_id,
            board_id=task.board_id,
            section_id=task.section_id,
            parent_id=task.parent_id,
            title=f"{task.title} (copy)",
            description=task.description,
            priority=task.priority,
            recurrence=task.recurrence,
            custom_values=task.custom_values,
            start_date=task.start_date,
            due_date=task.due_date,
            sort_order=task.sort_order + 1,
            created_by=user,
        )
        copy.labels.set(task.labels.all())
        TaskAssignment.objects.bulk_create(
            TaskAssignment(task=copy, membership_id=a.membership_id, volunteer_id=a.volunteer_id, assigned_by=user)
            for a in task.assignments.all()
        )
        for sub in task.subtasks.all():
            sub_copy = Task.objects.create(
                charity_id=sub.charity_id,
                board_id=sub.board_id,
                parent=copy,
                title=sub.title,
                description=sub.description,
                priority=sub.priority,
                sort_order=sub.sort_order,
                created_by=user,
            )
            sub_copy.labels.set(sub.labels.all())
        log_activity(copy, TaskActivity.Type.CREATED, user, {"duplicated_from": str(task.id)})
    return copy


async def duplicate_task(task: Task, user) -> Task:
    return await sync_to_async(_duplicate_task_sync)(task, user)


# ── ICS export ──


def build_ics_sync(tasks: list[Task], calendar_name: str) -> str:
    lines = ics.header(calendar_name, "Tasks")
    for task in tasks:
        if not task.due_date:
            continue
        due = task.due_date.strftime("%Y%m%d")
        title = ics.escape_text(task.title)
        lines += [
            "BEGIN:VEVENT",
            f"UID:task-{task.id}@charity-manager",
            f"DTSTART;VALUE=DATE:{due}",
            f"SUMMARY:{title}",
            f"STATUS:{'COMPLETED' if task.is_completed else 'CONFIRMED'}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(ics.fold(line) for line in lines) + "\r\n"


# ── Reordering ──


def _reorder_tasks_sync(charity_id: UUID, board_id: UUID, section_id, task_ids: list[UUID], user) -> None:
    """Set the order of tasks within a section (and move them there).

    Only top-level tasks of the given board are affected; ids not on the
    board are ignored so a stale client can't reorder foreign rows.
    """
    if section_id is not None and not TaskSection.objects.filter(id=section_id, board_id=board_id).exists():
        raise HTTPException(status_code=404, detail="error.tasks.section_not_found")

    valid = {
        t.id: t
        for t in Task.objects.filter(charity_id=charity_id, board_id=board_id, parent__isnull=True, id__in=task_ids)
    }
    with transaction.atomic():
        for index, task_id in enumerate(task_ids):
            task = valid.get(task_id)
            if not task:
                continue
            changed = []
            if task.sort_order != index:
                task.sort_order = index
                changed.append("sort_order")
            if task.section_id != section_id:
                task.section_id = section_id
                changed.append("section_id")
                log_activity(task, TaskActivity.Type.MOVED, user)
            if changed:
                changed.append("updated_at")
                task.save(update_fields=changed)


async def reorder_tasks(charity_id: UUID, board_id: UUID, section_id, task_ids: list[UUID], user) -> None:
    await sync_to_async(_reorder_tasks_sync)(charity_id, board_id, section_id, task_ids, user)


def _reorder_sections_sync(board_id: UUID, section_ids: list[UUID]) -> None:
    valid = {s.id: s for s in TaskSection.objects.filter(board_id=board_id, id__in=section_ids)}
    with transaction.atomic():
        for index, section_id in enumerate(section_ids):
            section = valid.get(section_id)
            if section and section.sort_order != index:
                section.sort_order = index
                section.save(update_fields=["sort_order"])


async def reorder_sections(board_id: UUID, section_ids: list[UUID]) -> None:
    await sync_to_async(_reorder_sections_sync)(board_id, section_ids)


# ── Board people (unified assignees) ──


def _board_people_sync(charity_id: UUID, board_id: UUID) -> list[dict]:
    """Everyone assigned to any task on the board, with open/done counts."""
    assignments = TaskAssignment.objects.filter(task__board_id=board_id, task__charity_id=charity_id).select_related(
        "membership__user", "volunteer", "task"
    )
    people: dict[tuple, dict] = {}
    for a in assignments:
        if a.membership_id and a.membership and a.membership.user:
            key = ("member", a.membership_id)
            name = a.membership.user.full_name
            photo = ""
        elif a.volunteer_id and a.volunteer:
            key = ("volunteer", a.volunteer_id)
            name = a.volunteer.full_name
            photo = a.volunteer.photo.url if a.volunteer.photo else ""
        else:
            continue
        entry = people.setdefault(
            key,
            {
                "kind": key[0],
                "membership_id": a.membership_id,
                "volunteer_id": a.volunteer_id,
                "name": name,
                "photo": photo,
                "open_count": 0,
                "completed_count": 0,
            },
        )
        if a.task.is_completed:
            entry["completed_count"] += 1
        else:
            entry["open_count"] += 1
    return sorted(people.values(), key=lambda p: (-(p["open_count"] + p["completed_count"]), p["name"]))


async def board_people(charity_id: UUID, board_id: UUID) -> list[dict]:
    return await sync_to_async(_board_people_sync)(charity_id, board_id)
