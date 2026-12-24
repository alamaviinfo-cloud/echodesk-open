"""A volunteer's age as staff verified it (`apps.volunteers.minors`)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from apps.volunteers import minors
from apps.volunteers.models import Volunteer
from apps.volunteers.sensitive import sensitive_view_sync

router = APIRouter(prefix="/charities/{charity_id}/volunteers/{volunteer_id}", tags=["volunteers"])

_view = Depends(require_permission("volunteers.view"))
_verify = Depends(require_permission("volunteers.verify_dob"))


class AgeOut(BaseModel):
    date_of_birth: date | None
    dob_verified_at: datetime | None
    dob_verified_by_name: str = ""
    # `minor`: staff verified a date under 18, so the person cannot be a volunteer and staff should end the record.
    age_status: Literal["adult", "minor", "unverified"]


class VerifyDobIn(BaseModel):
    date_of_birth: date


def _volunteer_sync(charity, volunteer_id) -> Volunteer:
    volunteer = (
        Volunteer.objects.select_related("dob_verified_by")
        .filter(id=volunteer_id, charity=charity, is_deleted=False)
        .first()
    )
    if volunteer is None:
        raise HTTPException(status_code=404, detail="error.volunteer.not_found")
    return volunteer


def _age_out(volunteer: Volunteer, *, can_see_dob: bool) -> dict:
    """The date itself only for owners, `volunteers.view_sensitive` and `volunteers.verify_dob`; everyone with
    `volunteers.view` sees the status."""
    verifier = volunteer.dob_verified_by if volunteer.dob_verified_at else None
    return {
        "date_of_birth": volunteer.date_of_birth if can_see_dob else None,
        "dob_verified_at": volunteer.dob_verified_at,
        "dob_verified_by_name": verifier.full_name if verifier else "",
        "age_status": minors.age_status(volunteer),
    }


def _age_sync(charity, volunteer_id, user) -> dict:
    volunteer = _volunteer_sync(charity, volunteer_id)
    return _age_out(volunteer, can_see_dob=sensitive_view_sync(user, charity).date_of_birth)


def _verify_sync(charity, volunteer_id, birth: date, user) -> dict:
    volunteer = _volunteer_sync(charity, volunteer_id)
    try:
        minors.verify_date_of_birth(volunteer, birth, user)
    except minors.MinorsError as err:
        raise HTTPException(status_code=err.status_code, detail=err.code) from None
    return _age_out(volunteer, can_see_dob=True)  # the route needs volunteers.verify_dob


def _unverify_sync(charity, volunteer_id) -> dict:
    volunteer = minors.clear_date_of_birth_verification(_volunteer_sync(charity, volunteer_id))
    return _age_out(volunteer, can_see_dob=True)  # the route needs volunteers.verify_dob


@router.get("/age", response_model=AgeOut, dependencies=[_view])
async def volunteer_age(volunteer_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await sync_to_async(_age_sync)(charity, volunteer_id, user)


@router.post("/date-of-birth/verify", response_model=AgeOut, dependencies=[_verify])
async def verify_date_of_birth(
    volunteer_id: UUID, body: VerifyDobIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    """Staff checked the date against an ID; only this makes someone an adult."""
    return await sync_to_async(_verify_sync)(charity, volunteer_id, body.date_of_birth, user)


@router.delete("/date-of-birth/verify", response_model=AgeOut, dependencies=[_verify])
async def unverify_date_of_birth(volunteer_id: UUID, charity=Depends(get_charity_from_path)):
    return await sync_to_async(_unverify_sync)(charity, volunteer_id)
