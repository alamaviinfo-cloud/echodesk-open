"""`GET /api/v1/private-files/{token}`: the bytes behind a per-viewer link (`apps.uploads.links`).

Unauthenticated on purpose (links work in `<a href>` / `<img src>`): the token names its viewer, and the viewer's
access is checked again at every request. Whoever holds the URL acts with that viewer's access until the link
ends (at most 30 minutes): a capability, kept out of the access log by `core.log_formatting`. One `Range` per
request (206 / 416), `nosniff`, a sandbox CSP, and inline only for types a browser cannot execute.
"""

from asgiref.sync import sync_to_async
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from apps.uploads import links

public_router = APIRouter(prefix="/private-files", tags=["files"])

NOT_FOUND = "error.files.not_found"


def _open_sync(token: str, range_header: str | None):
    from api.utils import content_disposition

    try:
        target = links.resolve(token)
    except links.LinkInvalid:
        raise HTTPException(status_code=404, detail=NOT_FOUND) from None
    try:
        size = target.field.size
        source = target.field.storage.open(target.field.name, "rb")
    except FileNotFoundError, OSError:
        raise HTTPException(status_code=404, detail=NOT_FOUND) from None
    inline = target.mime in links.INLINE_SAFE
    headers = {
        "Content-Disposition": content_disposition(target.name, "inline" if inline else "attachment"),
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'",
        "Cache-Control": "private, max-age=300",
        "Accept-Ranges": "bytes",
    }
    try:
        wanted = links.parse_range(range_header, size)
    except links.RangeNotSatisfiable:
        source.close()
        return None, size, headers, None
    start, length, status = (wanted.start, wanted.length, 206) if wanted else (0, size, 200)
    if wanted:
        headers["Content-Range"] = f"bytes {wanted.start}-{wanted.end}/{size}"
    headers["Content-Length"] = str(length)
    media_type = target.mime if inline else "application/octet-stream"
    return (source, start, length, status, media_type), size, headers, True


@public_router.get("/{token}")
async def serve_private_file(token: str, request: Request):
    opened, size, headers, satisfiable = await sync_to_async(_open_sync)(token, request.headers.get("range"))
    if not satisfiable:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}", "Accept-Ranges": "bytes"})
    source, start, length, status, media_type = opened
    return StreamingResponse(
        links.iter_range(source, start, length), status_code=status, media_type=media_type, headers=headers
    )
