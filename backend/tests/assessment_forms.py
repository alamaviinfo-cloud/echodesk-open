"""Helpers for tests about household assessments: a round, a filled-in form, a save, a sheet to import."""

import io

from openpyxl import Workbook

from tests.conftest import auth_headers

MARY = {"given_name": "Mary", "family_name": "Example", "birth_year": 1988, "gender": "female", "relation": "head"}
SARA = {
    "given_name": "Sara", "family_name": "Example", "birth_year": 2015, "gender": "female", "relation": "child",
    "school_work": "in_school",
}  # fmt: skip
ADAM = {
    "given_name": "Adam", "family_name": "Example", "birth_year": 2018, "gender": "male", "relation": "child",
    "school_work": "in_school",
}  # fmt: skip
PHONE = "+90 555 000 00 01"
SIGNATURE = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def url(charity, path: str = "") -> str:
    return f"/api/v1/charities/{charity.id}{path}"


async def make_round(client, charity, user, prefix: str = "HHA", **extra) -> dict:
    body = {"name": "Household visits", "code_prefix": prefix, **extra}
    response = await client.post(url(charity, "/assessment-rounds"), json=body, headers=auth_headers(user))
    assert response.status_code == 201, response.text
    return response.json()


def form(round_id, **extra) -> dict:
    """A whole form of a new household, with consent; `household_id` in `extra` takes the place of the new one."""
    body = {
        "round_id": str(round_id),
        "household": {"head_name": "Mary Example", "phone": PHONE, "community": "North", "city": "Sampletown"},
        "visit_date": "2026-11-20",
        "region": "Riverside",
        "consent_given": True,
        "consent_by": "head",
        "head_full_name": "Mary Example",
        "head_gender": "female",
        "head_relation_to_children": "mother",
        "head_marital_status": "widowed",
        "income_sources": ["daily_work"],
        "monthly_income_band": "under_5000",
        "origin_country": "Exampleland",
        "legal_status": "residence_permit",
        "document_type": "residence_permit_card",
        "document_number": "TEST-0056",
        "chronic_illness": "yes",
        "wg_walking": "some_difficulty",
        "interventions": ["orphan_sponsorship", "monthly_food", "winter_kit"],
        "mother_needs": ["vocational_training"],
        "observation": "The flat is damp.",
        "members": [dict(MARY), dict(SARA), dict(ADAM)],
        **extra,
    }
    if body.get("household_id"):
        body["household_id"] = str(body["household_id"])
        body.pop("household")
    return body


async def save(client, charity, user, body: dict):
    return await client.post(url(charity, "/assessments"), json=body, headers=auth_headers(user))


async def saved(client, charity, user, body: dict) -> dict:
    response = await save(client, charity, user, body)
    assert response.status_code == 201, response.text
    return response.json()


def next_version(first: dict, round_id, **extra) -> dict:
    return form(round_id, household_id=first["household"]["id"], based_on_id=first["id"], **extra)


async def read(client, charity, user, path: str, **params) -> dict:
    response = await client.get(url(charity, path), params=params, headers=auth_headers(user))
    assert response.status_code == 200, (path, response.text)
    return response.json()


HEADER = [
    "Household code", "Head of household", "Phone", "Community", "Region", "Consent", "Interventions", "Member name",
    "Birth year", "Gender", "Relation",
]  # fmt: skip


def sheet(rows: list[list], header: list[str] = HEADER) -> bytes:
    workbook = Workbook()
    for row in [header, *rows]:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


async def upload(client, charity, user, path: str, content: bytes, **fields):
    files = {"file": ("households.xlsx", content, "application/octet-stream")}
    data = {key: str(value) for key, value in fields.items()}
    return await client.post(url(charity, path), files=files, data=data, headers=auth_headers(user))


async def commit(client, charity, user, content: bytes, round_id, dry_run: bool = False) -> dict:
    response = await upload(
        client, charity, user, "/assessments/import/commit", content, round_id=round_id,
        dry_run="true" if dry_run else "false",
    )  # fmt: skip
    assert response.status_code == 200, response.text
    return response.json()
