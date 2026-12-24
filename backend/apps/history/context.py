"""Who is changing data right now, carried alongside the request.

A pure ASGI middleware opens one `ChangeContext` per HTTP request; the auth
dependency fills in the actor; importers and the undo service open nested
contexts with their own source. The object is mutable and
shared by reference, so model signals running in `sync_to_async` threads see
the actor even though it was set after the context was copied.
"""

import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace


class Source:
    USER = "user"
    IMPORT = "import"
    SYSTEM = "system"
    REVERT = "revert"

    CHOICES = (
        (USER, "User"),
        (IMPORT, "Import"),
        (SYSTEM, "System"),
        (REVERT, "Undo"),
    )


@dataclass
class ChangeContext:
    request_id: uuid.UUID = field(default_factory=uuid.uuid4)
    actor_id: uuid.UUID | None = None
    source: str = Source.SYSTEM
    # Finer detail shown next to the source, for example the kind of import.
    label: str = ""
    # Set while undoing a history entry, so the entries the undo writes point back at it.
    reverting_entry_id: uuid.UUID | None = None


_current: ContextVar[ChangeContext | None] = ContextVar("history_change_context", default=None)


def current() -> ChangeContext:
    """The active context; outside any request a fresh system context per call."""
    return _current.get() or ChangeContext()


def set_actor(user_id) -> None:
    ctx = _current.get()
    if ctx is not None and ctx.actor_id is None:
        ctx.actor_id = user_id


@contextmanager
def opened(**values):
    """A fresh context for one request/job (replaces whatever was active)."""
    token = _current.set(ChangeContext(**values))
    try:
        yield _current.get()
    finally:
        _current.reset(token)


@contextmanager
def nested(**overrides):
    """A child of the active context: same actor unless overridden, own source/label/request id."""
    parent = _current.get() or ChangeContext()
    overrides.setdefault("request_id", uuid.uuid4())
    child = replace(parent, **overrides)
    token = _current.set(child)
    try:
        yield child
    finally:
        _current.reset(token)
