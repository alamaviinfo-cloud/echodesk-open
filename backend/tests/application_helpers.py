"""Shared builders of the application form tests: a volunteer form, a form asking for help, and filling them in."""

import json

from apps.applications.models import ApplicationSubmission
from tests.conftest import auth_headers
from tests.task_helpers import url

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
STATUS = "/api/v1/public/applications/status"

NAMES = [
    {"maps_to": "first_name", "label": "First name", "required": True},
    {"maps_to": "last_name", "label": "Last name", "required": True},
]
FIELDS = {
    "volunteer": [
        *NAMES,
        {"maps_to": "email", "label": "E-mail", "required": True},
        {"maps_to": "phone", "label": "Phone", "required": True},
        {"maps_to": "city", "label": "City"},
        {"maps_to": "skills", "label": "Skills"},
        {"maps_to": "date_of_birth", "label": "Date of birth"},
        {"label": "Can you drive?", "field_type": "yes_no"},
        {"label": "CV", "field_type": "file"},
    ],
    "beneficiary": [
        *NAMES,
        {"maps_to": "phone", "label": "Phone", "required": True},
        {"maps_to": "date_of_birth", "label": "Date of birth"},
        {"maps_to": "national_id_number", "label": "ID number"},
        {"maps_to": "household_size", "label": "People at home"},
        {"maps_to": "city", "label": "City"},
        {"label": "Tell us more", "field_type": "long_text", "is_sensitive": True},
        {"label": "Report", "field_type": "file"},
    ],
}
HELPER = {
    "first_name": "Helper",
    "last_name": "Example",
    "email": "helper@example.org",
    "phone": "+90 555 000 00 01",
    "city": "Sampletown",
    "skills": "Cooking, Driving",
    "date_of_birth": "1990-04-12",
    "Can you drive?": True,
}
FAMILY = {
    "first_name": "Mary",
    "last_name": "Example",
    "phone": "+90 555 000 00 02",
    "date_of_birth": "1980-04-02",
    "national_id_number": "TEST-0001",
    "household_size": 5,
    "city": "Sampletown",
    "Tell us more": "Private story",
}
ANSWERS = {"volunteer": HELPER, "beneficiary": FAMILY}


async def new_form(client, charity, user, kind: str = "volunteer", **extra) -> dict:
    body = {"kind": kind, "title": f"Sample {kind} form", "fields": FIELDS[kind], **extra}
    made = await client.post(url(charity, "/application-forms"), json=body, headers=auth_headers(user))
    assert made.status_code == 201, made.text
    return made.json()


def public_url(form: dict, suffix: str = "") -> str:
    return f"/api/v1/public/forms/{form['public_token']}{suffix}"


async def apply(client, form: dict, *, files: dict | None = None, payload: dict | None = None, **changed):
    """Read the public form and send it: the kind's usual answers with `changed` (by field key or label)."""
    page = (await client.get(public_url(form))).json()
    ids = {field["maps_to"] or field["label"]: field["id"] for field in page["fields"]}
    answers = {ids[key]: value for key, value in {**ANSWERS[form["kind"]], **changed}.items()}
    body = {"answers": answers, "consent": True, "ticket": page["ticket"], **(payload or {})}
    parts = [(f"file_{ids[key]}", part) for key, part in (files or {}).items()]
    return await client.post(
        public_url(form, "/submit"), data={"payload": json.dumps(body)}, files=parts or [("unused", ("", b""))]
    )


async def applied(client, form: dict, **kwargs) -> ApplicationSubmission:
    sent = await apply(client, form, **kwargs)
    assert sent.status_code == 201, sent.text
    return await ApplicationSubmission.objects.aget(reference_code=sent.json()["reference_code"])


async def decide(client, charity, user, application, action: str, note: str = ""):
    path = url(charity, f"/applications/{application.id}/{action}")
    return await client.post(path, json={"note": note}, headers=auth_headers(user))
