"""The caller's boards and tasks. The rule is `apps/tasks/visibility.py`: whatever serves or writes a board or a task on
a person's behalf goes through `TaskViewer`; system jobs have no viewer."""

from functools import cached_property

from django.db.models import Q, QuerySet
from fastapi import HTTPException

from apps.tasks import visibility
from apps.tasks.models import Task, TaskBoard

BOARD_NOT_FOUND = "error.tasks.board_not_found"
TASK_NOT_FOUND = "error.tasks.not_found"


class TaskViewer:
    def __init__(self, charity, user):
        self.charity = charity
        self.user = user

    @cached_property
    def sees_all(self) -> bool:
        return visibility.sees_all(self.charity, self.user)

    def boards(self) -> QuerySet:
        boards = TaskBoard.objects.filter(charity=self.charity)
        return boards if self.sees_all else boards.none()

    def tasks(self) -> QuerySet:
        """Every task of the organization, or only their own (`apps/tasks/visibility.py`)."""
        return visibility.visible_tasks(self.charity, self.user)

    def bells(self, qs: QuerySet) -> QuerySet:
        """`Notification` rows without those naming a task they no longer see (taken off it, permission gone)."""
        if self.sees_all:
            return qs
        return qs.filter(Q(task__isnull=True) | Q(task__in=self.tasks()))

    def board_or_404(self, board_id) -> TaskBoard:
        board = self.boards().filter(id=board_id).first()
        if board is None:
            raise HTTPException(status_code=404, detail=BOARD_NOT_FOUND)
        return board

    def task_or_404(self, task_id) -> Task:
        task = self.tasks().filter(id=task_id).first()
        if task is None:
            raise HTTPException(status_code=404, detail=TASK_NOT_FOUND)
        return task
