"""One person's notification preferences (`/charities/{id}/notification-preferences`).

Per type group: whether the daily e-mail digest counts it. The bell and the in-app list are always on
(`locked_in_app`). Members only, and the caller's own rows only: there is no way to name another person.
"""

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.dependencies import get_charity_from_path, get_current_user, require_membership
from apps.notifications import preferences


class PreferenceIn(BaseModel):
    group: str
    email: bool


class PreferenceOut(BaseModel):
    group: str
    email: bool
    locked_in_app: bool = True


router = APIRouter(
    prefix="/charities/{charity_id}/notification-preferences",
    tags=["notifications"],
    dependencies=[Depends(require_membership())],
)


@router.get("", response_model=list[PreferenceOut])
async def read_preferences(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await sync_to_async(preferences.for_person)(charity.id, user.id)


@router.put("", response_model=list[PreferenceOut])
async def save_preferences(
    body: list[PreferenceIn], charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    try:
        return await sync_to_async(preferences.save)(charity.id, user.id, {row.group: row.email for row in body})
    except preferences.UnknownGroup:
        raise HTTPException(status_code=422, detail="error.notifications.unknown_group") from None
