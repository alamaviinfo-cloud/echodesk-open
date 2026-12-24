"""Opens a change-history context for every HTTP request (see apps.history.context).

Pure ASGI, so the context is set and reset around the whole request in the
request's own task — nothing leaks into the next request (or into tests that
call the app in-process).
"""

from apps.history import context


class ChangeContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        with context.opened(source=context.Source.USER):
            await self.app(scope, receive, send)
