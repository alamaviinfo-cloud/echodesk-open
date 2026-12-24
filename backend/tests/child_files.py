"""Helpers for tests about child files: staff with an open section, requests, a file in one call."""

from datetime import date, timedelta

from asgiref.sync import sync_to_async

from apps.beneficiaries.models import BeneficiaryHousehold
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules, unlock_orphans

PROGRAM = "orphans.program"
# The programme team without the protection track (`orphans.protection`) and without decisions.
TEAM = (
    PROGRAM, "orphans.edit", "orphans.identity", "orphans.health", "orphans.settings", "orphans.import",
    "orphans.export",
)  # fmt: skip
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()
CHILD = {"first_name": "Sara", "last_name": "Example", "gender": "female", "date_of_birth": "2016-03-14"}
BROTHER = {"first_name": "Adam", "last_name": "Example", "gender": "male", "date_of_birth": "2014-02-02"}
WELLBEING = {
    "assessed_on": YESTERDAY, "nutrition": 3, "shelter_care": 3, "protection": 3, "health": 3, "psychosocial": 3,
    "education": 3,
}  # fmt: skip


def url(charity, suffix: str = "") -> str:
    return f"/api/v1/charities/{charity.id}/orphans{suffix}"


def staff_with(charity, make_user, email: str, *codenames: str, unlocked: bool = True):
    """A member with exactly these permissions, whose sign-in has the section open (unless `unlocked=False`)."""
    user = member_with(charity, make_user, email, *codenames)
    if unlocked:
        unlock_orphans(user, charity)
    return user


async def astaff(charity, make_user, email: str, *codenames: str, unlocked: bool = True):
    return await sync_to_async(staff_with)(charity, make_user, email, *codenames, unlocked=unlocked)


def modules_on(*charities) -> None:
    for charity in charities:
        switch_modules(charity, orphans=True, beneficiaries=True, surveys=True, applications=True)


def new_household(charity, code: str = "H-2026-0001", head: str = "Mary Example", **fields):
    return BeneficiaryHousehold.objects.create(charity=charity, code=code, head_name=head, **fields)


def payload(household, **extra) -> dict:
    return {
        "household_id": str(household.id),
        "child": dict(CHILD),
        "father_status": "deceased",
        "mother_status": "alive",
        "lives_with": "mother",
        "legal_representative": "custodial_parent",
        **extra,
    }


async def send(client, method: str, charity, user, path: str = "", body=None, **kwargs):
    if body is not None:
        kwargs["json"] = body
    return await client.request(method, url(charity, path), headers=auth_headers(user), **kwargs)


async def make_file(client, charity, user, household, **extra) -> dict:
    response = await send(client, "POST", charity, user, body=payload(household, **extra))
    assert response.status_code == 201, response.text
    return response.json()


async def record_visit(client, charity, user, orphan_id, **extra) -> dict:
    body = {"kind": "intake", "outcome": "done", "visit_date": YESTERDAY, **extra}
    response = await send(client, "POST", charity, user, f"/{orphan_id}/visits", body)
    assert response.status_code == 201, response.text
    return response.json()


async def submitted_file(client, charity, user, household, **extra) -> tuple[dict, dict]:
    """A file with its intake visit, waiting for a decision → (file, decision)."""
    made = await make_file(client, charity, user, household, **extra)
    await record_visit(client, charity, user, made["id"])
    response = await send(client, "POST", charity, user, f"/{made['id']}/submit", {})
    assert response.status_code == 201, response.text
    return made, response.json()


async def approve(client, charity, decider, decision_id, **body):
    return await send(client, "POST", charity, decider, f"/decisions/{decision_id}/approve", body)


async def accepted_file(client, charity, user, decider, household, **extra) -> dict:
    made, decision = await submitted_file(client, charity, user, household, **extra)
    response = await approve(client, charity, decider, decision["id"], to_status="active", note="Suitable")
    assert response.status_code == 200, response.text
    return made
