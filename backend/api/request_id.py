"""Tags every API request with an id: logged on each record (`core.log_formatting`) and returned as
`X-Request-ID`, so a user's error report can be matched to the server log line.

A well-formed id sent by the reverse proxy is kept (one id across proxy and app logs);
anything else is replaced. Pure ASGI, so the id is set and reset in the request's own task.
"""

import re
import uuid

from core.log_formatting import request_id_var

HEADER = b"x-request-id"
_ACCEPTED = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


class RequestIdMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope.get("headers") or []).get(HEADER, b"").decode("latin-1")
        request_id = incoming if _ACCEPTED.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)

        async def send_with_id(message):
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != HEADER]
                message = {**message, "headers": [*headers, (HEADER, request_id.encode("latin-1"))]}
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            request_id_var.reset(token)
