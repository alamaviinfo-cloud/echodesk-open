"""Checks that ids taken from a request body belong to the organization in the URL.

Routes resolve their path objects charity-scoped; ids that arrive in a body (a contact person, a bank
account, a file …) need the same check before they are stored. Use these helpers where a module has no
own lookup with a better error code.
"""

from collections.abc import Iterable

from asgiref.sync import sync_to_async
from fastapi import HTTPException

INVALID_REFERENCE = "error.isolation.invalid_reference"


def _clean(ids: Iterable) -> set:
    return {value for value in ids if value is not None}


def ensure_rows_sync(model, charity_id, ids: Iterable, *, lookup: str = "charity_id") -> None:
    """400 unless every id names a row of `model` whose `lookup` is this charity (None is skipped)."""
    wanted = _clean(ids)
    if not wanted:
        return
    found = model.objects.filter(**{lookup: charity_id, "id__in": wanted}).count()
    if found != len(wanted):
        raise HTTPException(status_code=400, detail=INVALID_REFERENCE)


def ensure_member_users_sync(charity_id, user_ids: Iterable) -> None:
    """400 unless every user id belongs to someone with a membership in this charity."""
    from apps.tenants.models import Membership

    wanted = _clean(user_ids)
    if not wanted:
        return
    found = Membership.objects.filter(charity_id=charity_id, user_id__in=wanted).values("user_id").distinct().count()
    if found != len(wanted):
        raise HTTPException(status_code=400, detail=INVALID_REFERENCE)


async def ensure_rows(model, charity_id, ids: Iterable, *, lookup: str = "charity_id") -> None:
    await sync_to_async(ensure_rows_sync)(model, charity_id, list(ids), lookup=lookup)


async def ensure_member_users(charity_id, user_ids: Iterable) -> None:
    await sync_to_async(ensure_member_users_sync)(charity_id, list(user_ids))
