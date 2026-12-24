"""Pydantic schemas for the task module."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from api.common_schemas import UpdateIn

TaskPriority = Literal["low", "normal", "high", "urgent"]
TaskRecurrence = Literal["none", "daily", "weekly", "monthly"]
CustomFieldType = Literal["text", "number", "select", "date"]


# ── Custom fields ──


class CustomFieldOut(BaseModel):
    id: UUID
    name: str
    field_type: CustomFieldType
    options: list[str]
    sort_order: int


class CustomFieldCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    field_type: CustomFieldType = "text"
    options: list[str] = []
    sort_order: int = 0


# ── Labels ──


class LabelOut(BaseModel):
    id: UUID
    name: str
    color: str


class LabelCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    color: str = "slate"


# ── Boards ──


class BoardCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    icon: str = "clipboard-list"
    color: str = "slate"


class BoardUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "is_archived"})
    _null_to_empty_fields = frozenset({"description", "icon", "color"})

    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    is_archived: bool | None = None


class BoardListItem(BaseModel):
    id: UUID
    name: str
    description: str
    icon: str
    color: str
    is_archived: bool
    open_count: int
    done_count: int
    created_at: datetime


class SectionOut(BaseModel):
    id: UUID
    name: str
    sort_order: int


class SectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    sort_order: int = 0


class SectionUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "sort_order"})

    name: str | None = Field(None, min_length=1, max_length=255)
    sort_order: int | None = None


# ── Tasks ──


class AssigneeRef(BaseModel):
    """A task assignee — either a member or a volunteer."""

    type: Literal["member", "volunteer"]
    membership_id: UUID | None = None
    volunteer_id: UUID | None = None
    name: str
    initials: str
    avatar_url: str = ""


class TaskListItem(BaseModel):
    id: UUID
    board_id: UUID
    section_id: UUID | None
    parent_id: UUID | None
    title: str
    is_completed: bool
    priority: TaskPriority
    start_date: date | None
    due_date: date | None
    assignees: list[AssigneeRef]
    labels: list[LabelOut]
    subtask_count: int
    subtask_done_count: int
    comment_count: int
    attachment_count: int
    blocked_by_count: int
    sort_order: int
    created_at: datetime


class BoardDetail(BaseModel):
    id: UUID
    name: str
    description: str
    icon: str
    color: str
    is_archived: bool
    sections: list[SectionOut]
    custom_fields: list[CustomFieldOut]
    tasks: list[TaskListItem]  # flat; subtasks reference parent_id
    created_at: datetime


class TaskCreateIn(BaseModel):
    board_id: UUID
    section_id: UUID | None = None
    parent_id: UUID | None = None
    title: str = Field(..., min_length=1, max_length=500)
    description: str = ""
    member_assignee_ids: list[UUID] = []
    volunteer_assignee_ids: list[UUID] = []
    priority: TaskPriority = "normal"
    recurrence: TaskRecurrence = "none"
    start_date: date | None = None
    due_date: date | None = None
    label_ids: list[UUID] = []
    sort_order: int = 0


class TaskUpdateIn(UpdateIn):
    _non_null_fields = frozenset({"title", "priority", "recurrence", "sort_order", "label_ids"})
    _null_to_empty_fields = frozenset({"description"})
    _null_to_dict_fields = frozenset({"custom_values"})

    title: str | None = Field(None, min_length=1, max_length=500)
    description: str | None = None
    section_id: UUID | None = None
    priority: TaskPriority | None = None
    recurrence: TaskRecurrence | None = None
    custom_values: dict | None = None
    start_date: date | None = None
    due_date: date | None = None
    label_ids: list[UUID] | None = None
    sort_order: int | None = None


class CompleteIn(BaseModel):
    completed: bool


class DependencyIn(BaseModel):
    blocked_by_id: UUID


class CommentIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=10_000)


class CommentOut(BaseModel):
    id: UUID
    author_name: str
    body: str
    created_at: datetime


class AttachmentOut(BaseModel):
    id: UUID
    name: str
    file_url: str
    uploaded_by_name: str
    uploaded_at: datetime


class ActivityOut(BaseModel):
    type: str
    actor_name: str
    meta: dict
    created_at: datetime


class BlockerRef(BaseModel):
    id: UUID
    title: str
    is_completed: bool


class TaskDetail(BaseModel):
    id: UUID
    charity_id: UUID
    board_id: UUID
    board_name: str
    section_id: UUID | None
    parent_id: UUID | None
    parent_title: str
    title: str
    description: str
    is_completed: bool
    completed_at: datetime | None
    completed_by_name: str
    priority: TaskPriority
    recurrence: TaskRecurrence
    custom_values: dict
    start_date: date | None
    due_date: date | None
    assignees: list[AssigneeRef]
    collaborator_membership_ids: list[UUID]
    labels: list[LabelOut]
    subtasks: list[TaskListItem]
    blocked_by: list[BlockerRef]
    blocking: list[BlockerRef]
    # Empty for someone who may edit tasks but not read their discussion; `comment_count` still says how many there are.
    comments: list[CommentOut]
    comment_count: int
    attachments: list[AttachmentOut]
    activity: list[ActivityOut]
    created_by_name: str
    created_at: datetime
    updated_at: datetime


class MyTaskItem(BaseModel):
    id: UUID
    title: str
    is_completed: bool
    priority: TaskPriority
    due_date: date | None
    board_id: UUID
    board_name: str
    labels: list[LabelOut]
    created_at: datetime


class MyTasksOut(BaseModel):
    count: int
    overdue: int
    results: list[MyTaskItem]


class MyTaskCountsOut(BaseModel):
    """Open tasks of the caller, for the phone tab badge (no rows)."""

    open: int
    overdue: int
    today: int


class AssigneeIn(BaseModel):
    type: Literal["member", "volunteer"]
    id: UUID


class WatcherIn(BaseModel):
    membership_id: UUID


class BulkActionIn(BaseModel):
    ids: list[UUID] = Field(..., min_length=1, max_length=200)
    action: Literal["complete", "reopen", "delete", "move"]
    section_id: UUID | None = None


class BulkActionOut(BaseModel):
    affected: int


class NotificationOut(BaseModel):
    id: UUID
    type: str
    actor_name: str
    task_id: UUID | None
    task_title: str
    board_id: UUID | None
    payload: dict
    read_at: datetime | None
    created_at: datetime


class NotificationsOut(BaseModel):
    unread: int
    results: list[NotificationOut]
    # More (older) rows after this page: `offset` + len(results) fetches them.
    has_more: bool = False


class MarkReadIn(BaseModel):
    ids: list[UUID] | None = None  # None = mark every one read


class ReorderTasksIn(BaseModel):
    section_id: UUID | None = None
    task_ids: list[UUID]


class ReorderSectionsIn(BaseModel):
    section_ids: list[UUID]


class BoardPerson(BaseModel):
    kind: Literal["member", "volunteer"]
    membership_id: UUID | None
    volunteer_id: UUID | None
    name: str
    initials: str
    avatar_url: str
    open_count: int
    completed_count: int
