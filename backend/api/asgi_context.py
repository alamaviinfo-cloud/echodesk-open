"""A sync thread and DB connection per API request, released as early as possible.

Django's own ASGIHandler runs every request inside asgiref's `ThreadSensitiveContext` and
closes its DB connections when the request ends. `/api/v1` bypasses that handler (the
dispatcher in `api/main.py` hands it straight to FastAPI), so without this
module every thread-sensitive `sync_to_async` call — Django's async ORM included — runs on ONE
shared thread per process: five concurrent 0.2 s ORM calls take a second, and that thread's
connection is never handed back.

- `RequestThreadContext(app)`: pure ASGI wrapper the dispatcher puts around FastAPI.
- `release_connections()`: hand the connection back before a long wait (a call to another service, a stream).

With Postgres "closing" returns the connection to the process pool (`core/settings/database.py`);
the next query takes one again.
"""

import anyio
from asgiref.sync import SyncToAsync, ThreadSensitiveContext, sync_to_async
from django.db import connections


def close_connections_sync() -> None:
    """Close the calling thread's open DB connections — what `django.db.close_old_connections`
    does at the end of a Django request, as CONN_MAX_AGE is 0 (the pool requires it) — except one
    inside an atomic block: it belongs to a sync caller that reached this code through
    `async_to_sync` (a background job, a test), and closing it would break its transaction."""
    for conn in connections.all(initialized_only=True):
        if conn.connection is not None and not conn.in_atomic_block:
            conn.close()


async def release_connections() -> None:
    """Close the current sync thread's DB connections (see `close_connections_sync`).

    Run in the caller's thread-sensitive context, so on the thread that opened them. Call it
    after the DB work and before a wait that does not need the database (a call to another
    service, a stream to the browser), so the pool slot is free in the meantime."""
    # Shielded: a request being cancelled must still hand its connection back.
    with anyio.CancelScope(shield=True):
        await sync_to_async(close_connections_sync)()


class RequestThreadContext:
    """Pure ASGI wrapper: each request gets its own sync thread (`ThreadSensitiveContext`) and
    its DB connections are closed on that thread when it ends — streaming responses included,
    which end when the stream does."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        # A request made in-process from inside another one shares the outer
        # request's thread and connection; the outer request closes them.
        owns_thread = SyncToAsync.thread_sensitive_context.get(None) is None
        async with ThreadSensitiveContext():
            try:
                await self.app(scope, receive, send)
            finally:
                if owns_thread:
                    await release_connections()
