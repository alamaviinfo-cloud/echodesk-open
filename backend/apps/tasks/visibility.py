"""Which tasks a person may see: the one rule behind the task routes, the bell, the files and the change history.

People who hold `tasks.view` (or `tasks.manage`) see every board and task of the organization. Anyone else sees only
their **own** tasks: the ones they are assigned to or watch, with their subtasks. Having created a task is not enough.

A child's file never becomes a task here: the orphans module keeps its own work items (`apps.orphans.tasks`) behind
its own shield, so nothing in this app needs to know about children.
"""

from django.db.models import Q, QuerySet

from apps.rbac.services import RBACService

from .models import Task, TaskAssignment

VIEW = "tasks.view"
MANAGE = "tasks.manage"


def sees_all(charity, user) -> bool:
    return RBACService.is_owner(user, charity) or RBACService.has_any_permission(user, charity, [VIEW, MANAGE])


def may_read(charity, user) -> bool:
    """Reads the discussion and opens the files: a role holding `tasks.manage` alone edits tasks but does neither."""
    return RBACService.is_owner(user, charity) or RBACService.has_permission(user, charity, VIEW)


def own_tasks_q(memberships) -> Q:
    """The person's own tasks and their subtasks. `memberships`: ids or a subquery."""
    # Subqueries, not joins: a caller may count or aggregate over the result.
    q = Q()
    for ids in (
        TaskAssignment.objects.filter(membership__in=memberships).values("task_id"),
        Task.collaborators.through.objects.filter(membership__in=memberships).values("task_id"),
    ):
        q |= Q(pk__in=ids) | Q(parent__in=ids)
    return q


def visible_tasks(charity, user) -> QuerySet:
    from apps.tenants.models import Membership

    tasks = Task.objects.filter(charity=charity)
    if sees_all(charity, user):
        return tasks
    active = Membership.objects.filter(charity=charity, user=user, status=Membership.Status.ACTIVE)
    return tasks.filter(own_tasks_q(active.values("pk")))


def who_sees(task, users) -> list:
    """`users` without those who may not see the task: a bell never names a task its reader cannot open."""
    return [user for user in users if user and visible_tasks(task.charity, user).filter(pk=task.pk).exists()]
