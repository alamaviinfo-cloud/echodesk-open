"""The gate in front of every request to an organization: a module that is off and a blocked organization refuse their
routes, however the organization's id is written, and so do the doors that need no sign-in (public forms, file links)."""

from urllib.parse import quote

import pytest
from asgiref.sync import sync_to_async
from django.apps import apps as django_apps
from django.core.files.base import ContentFile

from api.main import fastapi_app
from apps.modules.catalog import MODULE_KEYS, MODULES, effective_modules, module_for_segment
from apps.tenants.models import Charity
from apps.uploads import links
from tests.conftest import auth_headers
from tests.isolation_helpers import ModelFactory, operations
from tests.people import member_with, switch_modules
from tests.test_tenant_isolation import _url as url_of
from tests.upload_fixtures import PNG

pytestmark = pytest.mark.django_db(transaction=True)

OFF = "error.platform.module_disabled"
BLOCKED = "error.platform.charity_suspended"
C = "/charities/{charity_id}"
ORG_ROUTES = [(method, path) for method, path in operations(fastapi_app) if path.startswith((C, f"/rbac{C}"))]


def _segment(path: str) -> str:
    return path.split("/{charity_id}")[1].strip("/").split("/")[0]


def _module(path: str) -> str | None:
    return module_for_segment(_segment(path)) if path.startswith(C) else None


async def _refusals(client, charity, user, routes) -> dict:
    """{(method, path): the refusal's code, or the status of an answer that is none}"""
    found = {}
    for method, path in routes:
        answer = await client.request(method, url_of(path, charity.id), headers=auth_headers(user))
        found[method, path] = answer.json()["detail"] if answer.status_code == 403 else answer.status_code
    return found


# ── The catalog ──────────────────────────────────────────────────────────────


def test_every_segment_of_the_catalog_is_a_real_path():
    """A misspelled segment would leave a module's routes open while it is off."""
    segments = {_segment(path) for _, path in ORG_ROUTES}
    assert {segment for module in MODULES for segment in module.segments} <= segments
    core = segments - {segment for module in MODULES for segment in module.segments}
    assert core == {
        "", "assign-role", "audit", "auto-notifications", "bootstrap", "currencies", "files", "folders", "history",
        "invitations", "logo", "members", "modules", "my-permissions", "my-tasks", "notification-preferences",
        "notifications", "owner-invitation", "profile", "roles", "suggested-roles", "task-boards", "task-labels",
        "tasks", "teams", "unassign-role",
    }  # fmt: skip


def test_child_files_are_off_by_default_and_need_the_beneficiaries_module():
    assert effective_modules(Charity()) == ["beneficiaries", "surveys"]
    assert "orphans" in effective_modules(Charity(module_choices={"orphans": True}))
    assert "orphans" not in effective_modules(Charity(module_choices={"orphans": True, "beneficiaries": False}))


# ── Off and blocked ──────────────────────────────────────────────────────────


async def test_a_module_that_is_off_refuses_all_its_routes_even_to_the_owner(client, charity, owner_user):
    await sync_to_async(switch_modules)(charity, **dict.fromkeys(MODULE_KEYS, False))
    routes = [route for route in ORG_ROUTES if _module(route[1])]
    assert len(routes) > 180
    refused = await _refusals(client, charity, owner_user, routes)
    assert {route: code for route, code in refused.items() if code != OFF} == {}


async def test_switching_a_module_off_closes_only_its_own_routes(client, charity, owner_user):
    headers = auth_headers(owner_user)
    base = f"/api/v1/charities/{charity.id}"
    assert (await client.get(f"{base}/surveys", headers=headers)).status_code == 200

    states = await client.put(f"{base}/modules/surveys", json={"enabled": False}, headers=headers)
    assert states.status_code == 200
    # At once, not after the cached state has run out.
    refused = await client.get(f"{base}/surveys", headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (403, OFF)
    assert (await client.get(f"{base}/survey-responses", headers=headers)).json()["detail"] == OFF
    for open_path in ("households", "task-boards", "files", "members"):
        assert (await client.get(f"{base}/{open_path}", headers=headers)).status_code == 200

    await client.put(f"{base}/modules/surveys", json={"enabled": True}, headers=headers)
    assert (await client.get(f"{base}/surveys", headers=headers)).status_code == 200


async def test_only_who_may_edit_the_organization_switches_modules(client, charity, make_user):
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "charity.view")
    base = f"/api/v1/charities/{charity.id}/modules"
    assert (await client.get(base, headers=auth_headers(viewer))).status_code == 200
    refused = await client.put(f"{base}/orphans", json={"enabled": True}, headers=auth_headers(viewer))
    assert refused.status_code == 403
    await charity.arefresh_from_db()
    assert charity.module_choices == {}


async def _block(charity):
    from apps.modules import gate

    await Charity.objects.filter(id=charity.id).aupdate(is_active=False)
    await sync_to_async(gate.invalidate)(charity.id)


async def test_a_blocked_organization_answers_only_what_the_app_needs_to_say_so(client, charity, owner_user):
    await sync_to_async(switch_modules)(charity, **dict.fromkeys(MODULE_KEYS, True))
    await _block(charity)
    answers = await _refusals(client, charity, owner_user, ORG_ROUTES)
    assert {route: code for route, code in answers.items() if code != BLOCKED} == {
        ("GET", C): 200,
        ("GET", f"{C}/bootstrap"): 200,
    }


async def test_blocking_in_the_admin_site_takes_effect_at_once(client, charity, owner_user, make_user, settings):
    from django.test import Client

    settings.ROOT_URLCONF = "tests.admin_urls"

    url = f"/api/v1/charities/{charity.id}/members"
    assert (await client.get(url, headers=auth_headers(owner_user))).status_code == 200

    def block():
        browser = Client()
        browser.force_login(make_user(email="platform@example.org", is_superuser=True, is_staff=True))
        page = browser.get(f"/admin/tenants/charity/{charity.id}/change/")
        form = page.context["adminform"].form
        data = {name: form[name].value() for name in form.fields if form[name].value()}
        data["module_choices"] = "{}"
        for formset in page.context["inline_admin_formsets"]:
            management = formset.formset.management_form
            data |= {management.add_prefix(k): v for k, v in management.initial.items()}
            for row in formset.formset.initial_forms:
                data |= {row.add_prefix(k): row[k].value() for k in row.fields if row[k].value()}
        data.pop("is_active", None)
        saved = browser.post(f"/admin/tenants/charity/{charity.id}/change/", data)
        assert saved.status_code == 302, saved.context["errors"]

    await sync_to_async(block)()
    refused = await client.get(url, headers=auth_headers(owner_user))
    assert (refused.status_code, refused.json()["detail"]) == (403, BLOCKED)


# ── The organization's id in another spelling ────────────────────────────────

SPELLINGS = {
    "plain": str,
    "without dashes": lambda pk: pk.hex,
    "upper case": lambda pk: str(pk).upper(),
    "upper case without dashes": lambda pk: pk.hex.upper(),
    "braces": lambda pk: "{" + str(pk) + "}",
    "urn": lambda pk: f"urn:uuid:{pk}",
}


@pytest.mark.parametrize("spelling", SPELLINGS)
async def test_no_spelling_of_the_id_gets_past_the_gate(client, charity, owner_user, spelling):
    charity_id = quote(SPELLINGS[spelling](charity.id), safe="")
    headers = auth_headers(owner_user)
    survey_list, member_list = f"/api/v1/charities/{charity_id}/surveys", f"/api/v1/charities/{charity_id}/members"
    # The route itself takes this spelling: it answers while the module is on.
    assert (await client.get(survey_list, headers=headers)).status_code == 200

    await sync_to_async(switch_modules)(charity, surveys=False)
    refused = await client.get(survey_list, headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (403, OFF)

    assert (await client.get(member_list, headers=headers)).status_code == 200
    await _block(charity)
    refused = await client.get(member_list, headers=headers)
    assert (refused.status_code, refused.json()["detail"]) == (403, BLOCKED)


# ── Doors without a sign-in ──────────────────────────────────────────────────


@pytest.mark.parametrize("state", ["module off", "blocked"])
async def test_the_public_feedback_form_closes_with_its_module(client, charity, state):
    from apps.beneficiaries.models import BeneficiaryFeedback

    form = f"/api/v1/public/charities/{charity.id}/feedback-form"
    sent = {"charity_id": str(charity.id), "type": "complaint", "message": "The queue was long."}
    assert (await client.get(form)).status_code == 200
    assert (await client.post("/api/v1/public/beneficiary-feedback", json=sent)).status_code == 201

    if state == "blocked":
        await _block(charity)
    else:
        await sync_to_async(switch_modules)(charity, beneficiaries=False)
    # A blocked organization is refused by the gate already: its id is in the path.
    assert (await client.get(form)).status_code == (403 if state == "blocked" else 404)
    assert (await client.post("/api/v1/public/beneficiary-feedback", json=sent)).status_code == 404
    assert await BeneficiaryFeedback.objects.filter(charity=charity).acount() == 1


# Link kind → the model it opens, the file field, and the module it belongs to (None: core).
LINKS = {
    "file": ("files.CharityFile", "file", None),
    "task": ("tasks.TaskAttachment", "file", None),
    "volunteer_doc": ("volunteers.VolunteerDocument", "file", "volunteers"),
    "volunteer_cert": ("volunteers.VolunteerCertification", "document", "volunteers"),
    "aid_signature": ("beneficiaries.Distribution", "signature", "beneficiaries"),
    "survey_media": ("surveys.SurveyMedia", "file", "surveys"),
    "orphan_document": ("orphans.OrphanDocument", "file", "orphans"),
    "orphan_media": ("orphans.OrphanMedia", "file", "orphans"),
    "assessment_signature": ("assessments.HouseholdAssessment", "consent_signature", "beneficiaries"),
    "photo_import_page": ("photo_import.PhotoImportPage", "file", "orphans"),
    "photo_import_preview": ("photo_import.PhotoImportPage", "preview", "orphans"),
}


def test_every_link_kind_is_covered():
    assert set(LINKS) == set(links.KINDS)


@pytest.mark.parametrize("kind", LINKS)
async def test_a_file_link_ends_with_its_module_and_with_the_organization(client, charity, owner_user, make_user, kind):
    from tests.test_tenant_isolation import _open_orphan_section

    label, field, module = LINKS[kind]

    def prepare():
        switch_modules(charity, **dict.fromkeys(MODULE_KEYS, True))
        _open_orphan_section(owner_user, charity)
        rows = ModelFactory(charity, make_user, {"photo_import.PhotoImportDraft": {"created_by": owner_user}})
        row = rows.make(django_apps.get_model(label), **{field: ContentFile(PNG, name="picture.png")})
        return links.mint(kind, row.pk, viewer=owner_user.pk).split("/api/v1")[1]

    path = "/api/v1" + await sync_to_async(prepare)()
    opened = await client.get(path)
    assert (opened.status_code, opened.content) == (200, PNG)

    if module:
        await sync_to_async(switch_modules)(charity, **{module: False})
        assert (await client.get(path)).status_code == 404
        await sync_to_async(switch_modules)(charity, **{module: True})
        assert (await client.get(path)).status_code == 200
    await _block(charity)
    assert (await client.get(path)).status_code == 404
