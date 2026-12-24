"""HTTP side of the upload pipeline (`apps.uploads`): `accept` for route handlers, and the public route that serves
per-viewer links to private bytes (`routes.py`)."""

import asyncio

from fastapi import HTTPException, UploadFile

from apps.uploads import pipeline
from apps.uploads.pipeline import Policy, UploadRefused

__all__ = ["Policy", "accept", "accept_bytes", "pipeline"]


async def accept_bytes(data: bytes, name: str, policy: Policy) -> dict:
    """`pipeline.check` off the event loop: the virus scan and the re-encode block."""
    try:
        return await asyncio.to_thread(pipeline.check, data, name, policy)
    except UploadRefused as refused:
        raise HTTPException(status_code=refused.status, detail=refused.code) from None


async def accept(file: UploadFile, policy: Policy, *, fallback_name: str = "file") -> dict:
    """Read a request's file (never more than the policy's cap + 1 byte) through the pipeline. Every upload route
    calls this before it looks at the bytes."""
    data = await file.read(policy.max_bytes + 1)
    return await accept_bytes(data, file.filename or fallback_name, policy)
