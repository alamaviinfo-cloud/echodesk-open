"""Security headers on every /api/v1 response.

API answers are JSON, files and a few printable HTML documents: none is ever framed, none needs a
referrer, a camera or a microphone, and the browser must not guess their type. A header a route set
itself wins. Pure ASGI, like `api.request_id`, so it adds no task or buffering to streamed answers.

Every answer is personal data behind a sign-in: none may stay in the browser's disk cache after a lock, a sign-out
or on a shared device, so an answer without its own
Cache-Control gets `no-store` (+ `Pragma: no-cache` for old proxies). ETag routes keep working: the app sends
If-None-Match from its own memory (`useApi.getConditional`), never from the HTTP cache. A route that may be
cached says so itself.
"""

SECURITY_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"content-security-policy", b"frame-ancestors 'none'"),
    (
        b"permissions-policy",
        b"camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=(), browsing-topics=()",
    ),
)


NO_STORE: tuple[tuple[bytes, bytes], ...] = (
    (b"cache-control", b"no-store"),
    (b"pragma", b"no-cache"),
)


class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {name.lower() for name, _ in headers}
                headers.extend(header for header in SECURITY_HEADERS if header[0] not in present)
                if b"cache-control" not in present:
                    headers.extend(header for header in NO_STORE if header[0] not in present)
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)
