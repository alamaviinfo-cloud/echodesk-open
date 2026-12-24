"""Rows for the task tests."""

from apps.tasks.models import Task, TaskAssignment, TaskBoard
from apps.tenants.models import Membership


def url(charity, suffix: str = "") -> str:
    return f"/api/v1/charities/{charity.id}{suffix}"


def new_board(charity, name: str = "General") -> TaskBoard:
    return TaskBoard.objects.create(charity=charity, name=name)


def membership_of(user, charity) -> Membership:
    return Membership.objects.get(user=user, charity=charity)


def new_task(board, title: str = "Call the school", *, to=(), watched_by=(), **fields) -> Task:
    """`to`: users or volunteers it is assigned to; `watched_by`: users."""
    task = Task.objects.create(charity=board.charity, board=board, title=title, **fields)
    for who in to:
        if who._meta.label == "volunteers.Volunteer":
            TaskAssignment.objects.create(task=task, volunteer=who)
        else:
            TaskAssignment.objects.create(task=task, membership=membership_of(who, board.charity))
    task.collaborators.add(*(membership_of(user, board.charity) for user in watched_by))
    return task
