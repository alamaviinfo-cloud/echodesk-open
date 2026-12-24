"""Work that runs after the request, through Django's task framework (`django.tasks`).

Two ways in:

- a module-level function decorated with `@django.tasks.task`, queued with `.enqueue(...)`
  (`await .aenqueue(...)` from async code) — the Django-native API;
- `enqueue("api.module.function", *args, **kwargs)` for an existing plain function, without
  decorating it.

Arguments must be JSON-serialisable (ids, not model instances): with the database backend
they are stored in a row and the worker (`manage.py db_worker`) runs the function later, in
another process. With the immediate backend (development, tests) the function runs inline,
right away. Either way a failing task is logged and recorded, never raised to the caller.

Inside a transaction, queue with `enqueue_on_commit` so the worker never sees rows that
are rolled back (or not committed yet).
"""

from inspect import iscoroutinefunction

from asgiref.sync import async_to_sync
from django.db import transaction
from django.tasks import task
from django.utils.module_loading import import_string

# Only our own code may be named by a queued row: the worker imports whatever path a row holds.
ALLOWED_PREFIXES = ("api.", "apps.")


@task
def run_callable(func_path: str, args: list, kwargs: dict) -> None:
    func = resolve(func_path)
    if iscoroutinefunction(func):
        async_to_sync(func)(*args, **kwargs)
    else:
        func(*args, **kwargs)


def resolve(func_path: str):
    if not func_path.startswith(ALLOWED_PREFIXES):
        raise ValueError(f"tasks may only run functions under {ALLOWED_PREFIXES}, not {func_path!r}")
    return import_string(func_path)


def enqueue(func_path: str, *args, **kwargs):
    """Queue `func_path(*args, **kwargs)`; returns the task result handle. Sync code only."""
    resolve(func_path)  # a typo fails here, in the caller, not later in the worker
    return run_callable.enqueue(func_path, list(args), kwargs)


async def aenqueue(func_path: str, *args, **kwargs):
    """`enqueue` for async code (route handlers)."""
    resolve(func_path)
    return await run_callable.aenqueue(func_path, list(args), kwargs)


def enqueue_on_commit(func_path: str, *args, **kwargs) -> None:
    """Queue once the surrounding transaction commits (right away outside one)."""
    resolve(func_path)

    # A plain function: Django logs a failed robust hook by its `__qualname__`, which a `partial` lacks.
    def enqueue_now():
        enqueue(func_path, *args, **kwargs)

    transaction.on_commit(enqueue_now, robust=True)
