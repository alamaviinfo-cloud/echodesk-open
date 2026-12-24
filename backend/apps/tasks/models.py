import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage


class TaskBoard(models.Model):
    """A list of work of the organization: sections and tasks."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="task_boards",
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    icon = models.CharField(max_length=50, blank=True, default="clipboard-list")
    color = models.CharField(max_length=20, blank=True, default="slate")
    is_archived = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_task_boards",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["charity", "is_archived"])]

    def __str__(self):
        return f"{self.name} ({self.charity.slug})"


class TaskSection(models.Model):
    """Named group of tasks inside a board."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    board = models.ForeignKey(TaskBoard, on_delete=models.CASCADE, related_name="sections")
    name = models.CharField(max_length=255)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "created_at"]

    def __str__(self):
        return f"{self.name} ({self.board.name})"


class TaskLabel(models.Model):
    """Charity-scoped colored label."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="task_labels",
    )
    name = models.CharField(max_length=100)
    color = models.CharField(max_length=20, default="slate")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("charity", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class Task(models.Model):
    """A task or (via parent) a subtask."""

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Denormalized from board for cheap charity-wide queries (my-tasks, search).
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    board = models.ForeignKey(TaskBoard, on_delete=models.CASCADE, related_name="tasks")
    section = models.ForeignKey(
        TaskSection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subtasks",
    )
    title = models.CharField(max_length=500)
    description = models.TextField(blank=True, default="")
    # Assignees (members and/or volunteers) live on TaskAssignment; a task can have many.
    # `collaborators` are the watchers: members who hear about the task but aren't responsible.
    collaborators = models.ManyToManyField(
        "tenants.Membership",
        blank=True,
        related_name="collaborating_tasks",
    )
    labels = models.ManyToManyField(TaskLabel, blank=True, related_name="tasks")
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)

    class Recurrence(models.TextChoices):
        NONE = "none", "None"
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"

    # Completing a recurring task opens the next occurrence.
    recurrence = models.CharField(max_length=10, choices=Recurrence.choices, default=Recurrence.NONE)
    # Values keyed by TaskCustomField id (stringified UUID).
    custom_values = models.JSONField(default=dict, blank=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    sort_order = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_tasks",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "created_at"]
        indexes = [
            models.Index(fields=["charity", "is_completed"]),
            models.Index(fields=["board", "section"]),
        ]

    def __str__(self):
        return self.title


class TaskAssignment(models.Model):
    """A task assignee: either a member (login account) or a volunteer
    (a record staff keep, without a login). A task can have many."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="assignments")
    membership = models.ForeignKey(
        "tenants.Membership",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="task_assignments",
    )
    volunteer = models.ForeignKey(
        "volunteers.Volunteer",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="task_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["assigned_at"]
        constraints = [
            # Exactly one of membership / volunteer must be set.
            models.CheckConstraint(
                condition=(
                    models.Q(membership__isnull=False, volunteer__isnull=True)
                    | models.Q(membership__isnull=True, volunteer__isnull=False)
                ),
                name="taskassignment_one_assignee",
            ),
            models.UniqueConstraint(
                fields=["task", "membership"],
                condition=models.Q(membership__isnull=False),
                name="taskassignment_unique_member",
            ),
            models.UniqueConstraint(
                fields=["task", "volunteer"],
                condition=models.Q(volunteer__isnull=False),
                name="taskassignment_unique_volunteer",
            ),
        ]
        indexes = [
            models.Index(fields=["membership"]),
            models.Index(fields=["volunteer"]),
        ]


class TaskDependency(models.Model):
    """`task` is blocked by `blocked_by`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="dependencies")
    blocked_by = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="blocking")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("task", "blocked_by")


class TaskComment(models.Model):
    """A comment on a task, read by the people who may read the task (`tasks.view`). The text is kept out of the
    change history and of notifications, so deleting the row leaves no copy behind."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="task_comments",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


def task_attachment_path(instance, filename):
    """Private storage: one random directory per file so equal names never collide."""
    return f"tasks/{instance.task.charity_id}/{uuid.uuid4().hex}/{filename}"


class TaskAttachment(models.Model):
    """A file on a task. The bytes live on the private storage and are opened only through per-viewer links
    (`api.tasks.attachments.link_url`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to=task_attachment_path, storage=private_storage, max_length=255)
    name = models.CharField(max_length=255, blank=True, default="")
    mime_type = models.CharField(max_length=120, blank=True, default="")
    size = models.BigIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]


class TaskActivity(models.Model):
    """Append-only activity feed entry (created/completed/assigned/...)."""

    class Type(models.TextChoices):
        CREATED = "created", "Created"
        COMPLETED = "completed", "Completed"
        REOPENED = "reopened", "Reopened"
        ASSIGNED = "assigned", "Assigned"
        UNASSIGNED = "unassigned", "Unassigned"
        DUE_DATE = "due_date", "Due date changed"
        MOVED = "moved", "Moved to another section"
        COMMENTED = "commented", "Commented"
        ATTACHMENT = "attachment", "Attachment added"
        DEPENDENCY = "dependency", "Dependency changed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="activity")
    type = models.CharField(max_length=20, choices=Type.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "task activities"


class TaskCustomField(models.Model):
    """Board-scoped custom field definition (e.g. "Activity code")."""

    class FieldType(models.TextChoices):
        TEXT = "text", "Text"
        NUMBER = "number", "Number"
        SELECT = "select", "Select"
        DATE = "date", "Date"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    board = models.ForeignKey(TaskBoard, on_delete=models.CASCADE, related_name="custom_fields")
    name = models.CharField(max_length=100)
    field_type = models.CharField(max_length=10, choices=FieldType.choices, default=FieldType.TEXT)
    options = models.JSONField(default=list, blank=True, help_text="Choices for select fields.")
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "created_at"]
        unique_together = ("board", "name")


class Notification(models.Model):
    """In-app notification (the bell): assignment, comment, completion, reminder…"""

    class Type(models.TextChoices):
        TASK_ASSIGNED = "task_assigned", "Task assigned"
        TASK_COMMENTED = "task_commented", "Task commented"
        TASK_COMPLETED = "task_completed", "Task completed"
        TASK_DUE = "task_due", "Task due soon"
        FILE_EXPIRING = "file_expiring", "File expiring soon"
        # Staff-facing: someone applied through a public application form (`apps.applications`).
        VOLUNTEER_APPLICATION = "volunteer_application", "New volunteer application"
        BENEFICIARY_APPLICATION = "beneficiary_application", "New beneficiary application"
        AUTOMATIC = "automatic", "Automatic notice"  # `apps.autonotify`

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    type = models.CharField(max_length=32, choices=Type.choices)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, null=True, related_name="notifications")
    payload = models.JSONField(default=dict, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "read_at"]),
            # The bell's list: one person's notifications in one organization, newest first.
            models.Index(fields=["charity", "recipient", "-created_at", "-id"], name="tasks_notif_list_idx"),
        ]
