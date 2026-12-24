"""Photo import: who may use it, when it is off, whose drafts are whose, and its limits.

It lets papers about children leave for an AI provider and it spends money, so it is off until an owner switches it on,
every route asks for the import permissions and the unlocked orphan section, and a draft is its uploader's alone.
"""

import uuid
from decimal import Decimal

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone

from api.main import fastapi_app
from apps.beneficiaries.models import BeneficiaryHousehold
from apps.modules import gate
from apps.orphans.models import OrphanFile, OrphanStepUp
from apps.photo_import import conf
from apps.photo_import.models import PhotoImportAccessLog, PhotoImportDraft, PhotoImportPage, PhotoImportSettings
from apps.tenants.models import Membership
from apps.uploads import links
from apps.vision.models import VisionUsage
from config import settings as app_settings
from tests import photo_helpers as ph
from tests.conftest import auth_headers
from tests.isolation_helpers import operations
from tests.people import member_with, role_of, set_permissions, sign_in, switch_modules, unlock_orphans

pytestmark = pytest.mark.django_db(transaction=True)

LOCKED = "error.orphans.step_up_required"


@pytest.fixture
def claude(monkeypatch):
    return ph.install(monkeypatch).says(ph.LIST_ROWS)


@pytest.fixture
def org(charity, owner_user):
    """An organization with the orphan module and the photo import on; its owner has unlocked the section."""
    switch_modules(charity, orphans=True)
    PhotoImportSettings.objects.create(charity=charity, enabled=True)
    unlock_orphans(owner_user, charity)
    return charity


@pytest.fixture
def staff(org, make_user):
    """Makes a member with these permissions whose sign-in has unlocked the section."""

    def make(email, *codenames, charity=org):
        user = member_with(charity, make_user, email, *codenames)
        unlock_orphans(user, charity)
        return user

    return make


@pytest.fixture
def lister(staff):
    return staff("lister@example.org", *ph.LIST_PERMISSIONS)


def refused(response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["detail"]) == (status, code), response.text


def every_route(charity) -> list[tuple[str, str]]:
    found = [(m, p) for m, p in operations(fastapi_app) if "/orphans/photo-import" in p]
    assert len(found) >= 10
    return [
        (method, "/api/v1" + path.replace("{charity_id}", str(charity.id)).replace("{draft_id}", str(uuid.uuid4())))
        for method, path in found
    ]


# ── the door ──


async def test_every_route_asks_for_a_sign_in_an_import_permission_and_the_unlocked_section(
    client, org, other_charity, make_user, staff
):
    plain = await sync_to_async(staff)("plain@example.org", "beneficiaries.view", "orphans.program")
    await sync_to_async(switch_modules)(other_charity, orphans=True)
    stranger = await sync_to_async(member_with)(
        other_charity, make_user, "stranger@example.org", *ph.LIST_PERMISSIONS, "orphans.settings"
    )
    await sync_to_async(unlock_orphans)(stranger, other_charity)
    # Every right the feature knows, but this sign-in has not unlocked the section.
    locked = await sync_to_async(member_with)(
        org, make_user, "locked@example.org", *ph.LIST_PERMISSIONS, "orphans.settings", "assessments.manage"
    )
    await sync_to_async(sign_in)(locked)
    for method, path in await sync_to_async(every_route)(org):
        assert (await client.request(method, path)).status_code == 401, path
        for user in (plain, stranger):
            refused(await client.request(method, path, headers=auth_headers(user)), 403, "error.auth.permission_denied")
        refused(await client.request(method, path, headers=auth_headers(locked)), 403, LOCKED)


async def test_an_unlock_that_ran_out_closes_every_route(client, org, owner_user):
    await OrphanStepUp.objects.filter(user=owner_user).aupdate(expires_at=timezone.now())
    refused(await client.get(ph.url(org, "/status"), headers=auth_headers(owner_user)), 403, LOCKED)


async def test_with_the_orphan_module_off_or_the_organization_blocked_there_is_no_photo_import(
    client, org, owner_user, lister, claude
):
    made = (await ph.upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]
    page = await PhotoImportPage.objects.aget(draft_id=made["id"])
    link = ph.link_path(await sync_to_async(links.mint)("photo_import_page", page.id, viewer=lister.pk))
    assert (await client.get(link)).status_code == 200

    await sync_to_async(switch_modules)(org, orphans=False)
    refused(
        await client.get(ph.url(org, "/status"), headers=auth_headers(owner_user)),
        403,
        "error.platform.module_disabled",
    )
    assert (await client.get(link)).status_code == 404
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget(id=made["id"])
    assert (draft.status, draft.error_code) == ("failed", "error.platform.module_disabled")

    await sync_to_async(switch_modules)(org, orphans=True)
    second = (await ph.upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]
    org.is_active = False
    await org.asave(update_fields=["is_active"])
    gate.invalidate(org.id)
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget(id=second["id"])
    assert (draft.status, draft.error_code) == ("failed", "error.platform.charity_suspended")
    assert claude.requests == []


# ── the switch ──


async def test_only_an_owner_switches_it_on_and_until_then_nothing_is_taken(client, org, owner_user, staff, claude):
    await PhotoImportSettings.objects.all().adelete()
    admin = await sync_to_async(staff)("admin@example.org", *ph.LIST_PERMISSIONS, "orphans.settings")
    status = (await client.get(ph.url(org, "/status"), headers=auth_headers(admin))).json()
    assert status["enabled"] is False and status["can_toggle"] is False and status["can_view_log"] is True
    assert status["modes"] == {"form": False, "list": True, "document": False}

    refused(await ph.upload(client, org, admin, "list", [ph.photo()]), 403, "error.photo_import.off")
    body = {"enabled": True}
    # The settings permission is not enough: it is the owner's decision.
    response = await client.put(ph.url(org, "/settings"), json=body, headers=auth_headers(admin))
    refused(response, 403, "error.photo_import.toggle_forbidden")
    on = await client.put(ph.url(org, "/settings"), json=body, headers=auth_headers(owner_user))
    assert on.status_code == 200 and on.json()["enabled"] is True and on.json()["can_toggle"] is True
    assert await PhotoImportAccessLog.objects.filter(charity=org, action="switch_on", user=owner_user).aexists()
    assert (await ph.upload(client, org, admin, "list", [ph.photo()])).status_code == 202


async def test_switched_off_again_nothing_new_is_sent(client, org, owner_user, lister, claude):
    draft_id = (await ph.upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]["id"]
    await client.put(ph.url(org, "/settings"), json={"enabled": False}, headers=auth_headers(owner_user))
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    assert (draft.status, draft.error_code) == ("failed", "error.photo_import.off")
    refused(await ph.act(client, org, lister, draft_id, "retry"), 403, "error.photo_import.off")
    assert claude.requests == [] and not await VisionUsage.objects.aexists()


async def test_without_a_key_the_server_takes_and_sends_nothing(client, org, lister, claude, monkeypatch):
    queued = (await ph.upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]["id"]
    monkeypatch.setattr(app_settings.ai, "api_key", type(app_settings.ai.api_key)(""))
    status = (await client.get(ph.url(org, "/status"), headers=auth_headers(lister))).json()
    assert status["ai"] == {"ready": False, "problem": "error.vision.not_configured", "model": ph.MODEL}
    refused(await ph.upload(client, org, lister, "list", [ph.photo()]), 503, "error.vision.not_configured")
    assert await PhotoImportDraft.objects.acount() == 1  # the refused upload left nothing
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget(id=queued)
    assert (draft.status, draft.error_code) == ("failed", "error.vision.not_configured")
    assert claude.requests == [] and not await PhotoImportAccessLog.objects.filter(action="send").aexists()


# ── modes ──


async def test_each_mode_asks_for_its_own_permissions(client, org, staff, lister, claude):
    former = await sync_to_async(staff)("former@example.org", "assessments.manage")
    manager = await sync_to_async(staff)("manager@example.org", "orphans.settings")
    for user, mode in ((lister, "form"), (lister, "document"), (former, "list"), (former, "document"),
                       (manager, "list"), (manager, "form")):  # fmt: skip
        response = await ph.upload(client, org, user, mode, [ph.photo()])
        refused(response, 403, "error.photo_import.mode_forbidden")
    refused(await ph.upload(client, org, lister, "guess", [ph.photo()]), 400, "error.photo_import.bad_mode")
    for user in (lister, former):
        log = await client.get(ph.url(org, "/access-log"), headers=auth_headers(user))
        refused(log, 403, "error.photo_import.log_forbidden")
    assert (await client.get(ph.url(org, "/access-log"), headers=auth_headers(manager))).status_code == 200


async def test_a_document_goes_only_to_a_file_its_uploader_may_edit(
    client, org, other_charity, owner_user, staff, claude
):
    def files():
        out = []
        for charity in (org, other_charity):
            household = BeneficiaryHousehold.objects.create(charity=charity, code="H-1", head_name="Example")
            child = household.members.create(charity=charity, code="P-1", first_name="Child", last_name="Example")
            out.append(OrphanFile.objects.create(charity=charity, household=household, child=child, file_number="F-1"))
        return out

    mine, foreign = await sync_to_async(files)()
    keeper = await sync_to_async(staff)(
        "keeper@example.org", "orphans.import", "orphans.program", "orphans.identity", "orphans.edit_assigned"
    )

    async def send(user, orphan, **form):
        form = {"doc_type": "birth_certificate", **form}
        return await ph.upload(client, org, user, "document", [ph.photo()], orphan_id=str(orphan.id), **form)

    # Not the responsible worker of this file.
    refused(await send(keeper, mine), 403, "error.orphans.edit_forbidden")
    await OrphanFile.objects.filter(id=mine.id).aupdate(responsible_worker=keeper)
    assert (await send(keeper, mine)).status_code == 202
    refused(await send(keeper, mine, doc_type="anything"), 400, "error.photo_import.doc_type_required")
    assert (await send(owner_user, foreign)).status_code == 404  # another organization's file
    # Reassigned before its turn came: the job asks again.
    await OrphanFile.objects.filter(id=mine.id).aupdate(responsible_worker=owner_user)
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget()
    assert (draft.status, draft.error_code) == ("failed", "error.photo_import.access_lost")
    assert claude.requests == []


async def test_a_form_goes_only_to_a_round_of_the_organization(client, org, other_charity, owner_user, claude):
    from apps.assessments.models import AssessmentRound

    foreign = await AssessmentRound.objects.acreate(charity=other_charity, name="Round", code_prefix="HHA")
    refused(await ph.upload(client, org, owner_user, "form", [ph.photo()]), 400, "error.photo_import.round_required")
    response = await ph.upload(client, org, owner_user, "form", [ph.photo()], round_id=str(foreign.id))
    assert response.status_code == 404 and not await PhotoImportDraft.objects.aexists()


# ── a draft is its uploader's alone ──


async def test_nobody_else_reaches_a_draft_or_its_pages_not_even_an_owner(
    client, org, owner_user, lister, staff, claude
):
    draft_id = await ph.read_draft(client, org, lister, ph.LIST_ROWS, claude)
    colleague = await sync_to_async(staff)("colleague@example.org", *ph.LIST_PERMISSIONS)
    shown = await ph.detail(client, org, lister, draft_id)
    for other in (colleague, owner_user):
        headers = auth_headers(other)
        assert (await client.get(ph.url(org, "/drafts"), headers=headers)).json() == []
        for method, suffix, body in (
            ("GET", "", None),
            ("PATCH", "", {"groups": []}),
            ("POST", "/approve", {}),
            ("POST", "/reject", None),
            ("POST", "/retry", None),
            ("DELETE", "", None),
        ):
            path = ph.url(org, f"/drafts/{draft_id}{suffix}")
            refused(
                await client.request(method, path, json=body, headers=headers),
                404,
                "error.photo_import.draft_not_found",
            )
        for kind in ("photo_import_page", "photo_import_preview"):
            foreign = await sync_to_async(links.mint)(kind, shown["pages"][0]["id"], viewer=other.pk)
            assert (await client.get(ph.link_path(foreign))).status_code == 404
    assert not await OrphanFile.objects.aexists()


async def test_a_page_link_ends_with_the_uploaders_access(client, org, lister, claude):
    draft_id = await ph.read_draft(client, org, lister, ph.LIST_ROWS, claude)
    page = (await ph.detail(client, org, lister, draft_id))["pages"][0]
    link = ph.link_path(page["url"])
    assert (await client.get(link)).status_code == 200
    assert (await client.get(ph.link_path(page["preview_url"]))).status_code == 200

    role = await sync_to_async(role_of)(lister, org)
    await sync_to_async(set_permissions)(role, "orphans.program")
    assert (await client.get(link)).status_code == 404
    await sync_to_async(set_permissions)(role, *ph.LIST_PERMISSIONS)
    # The person locked the section on every sign-in.
    locked = await client.delete(f"/api/v1/charities/{org.id}/orphans/step-up", headers=auth_headers(lister))
    assert locked.status_code == 204
    assert (await client.get(link)).status_code == 404
    await sync_to_async(unlock_orphans)(lister, org)
    assert (await client.get(link)).status_code == 200
    await Membership.objects.filter(user=lister, charity=org).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(link)).status_code == 404


async def test_a_person_who_left_has_nothing_read_for_them(client, org, lister, claude):
    made = (await ph.upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]
    await Membership.objects.filter(user=lister, charity=org).aupdate(status=Membership.Status.SUSPENDED)
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget(id=made["id"])
    assert (draft.status, draft.error_code) == ("failed", "error.photo_import.access_lost")
    assert claude.requests == []


# ── limits ──


async def test_pages_per_upload_and_per_day_are_bounded(client, org, lister, claude, monkeypatch):
    monkeypatch.setattr(conf.settings, "pages_per_upload", 2)
    too_many = await ph.upload(client, org, lister, "list", [ph.photo()] * 3)
    refused(too_many, 413, "error.photo_import.too_many_pages")
    files = [("files", ("scan.pdf", ph.scanned_pdf(3), "application/pdf"))]
    pdf = await client.post(ph.url(org, "/uploads"), files=files, data={"mode": "list"}, headers=auth_headers(lister))
    refused(pdf, 413, "error.photo_import.too_many_pages")

    monkeypatch.setattr(conf.settings, "pages_per_day", 2)
    assert (await ph.upload(client, org, lister, "list", [ph.photo(), ph.photo()])).status_code == 202
    refused(await ph.upload(client, org, lister, "list", [ph.photo()]), 429, "error.photo_import.daily_pages_reached")

    monkeypatch.setattr(conf.settings, "pages_per_day", 200)
    monkeypatch.setattr(conf.settings, "max_send_mb", 0)
    refused(await ph.upload(client, org, lister, "list", [ph.photo()]), 413, "error.photo_import.draft_too_large")
    monkeypatch.setattr(conf.settings, "max_upload_mb", 0)
    refused(await ph.upload(client, org, lister, "list", [ph.photo()]), 413, "error.photo_import.upload_too_large")
    assert await PhotoImportPage.objects.acount() == 2


async def test_a_file_that_is_no_picture_is_refused_before_anything_is_stored(client, org, lister, claude):
    for content in (b"plain text", b"<html><script>alert(1)</script></html>", b"%PDF-1.4 broken"):
        response = await ph.upload(client, org, lister, "list", [content])
        assert response.status_code in (400, 415), response.text
    assert not await PhotoImportDraft.objects.aexists() and not await PhotoImportPage.objects.aexists()


@pytest.mark.parametrize(
    ("setting", "code"),
    [
        ("monthly_cap_usd", "error.vision.monthly_cap_reached"),
        ("server_monthly_cap_usd", "error.vision.server_cap_reached"),
    ],
)
async def test_past_a_monthly_cap_nothing_is_taken_or_sent(client, org, lister, claude, monkeypatch, setting, code):
    queued = (await ph.upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]["id"]
    monkeypatch.setattr(app_settings.ai, setting, Decimal("1"))
    # Not used up yet, but one more read could pass it.
    await VisionUsage.objects.acreate(charity=org, feature="photo_import", model=ph.MODEL, cost_usd=Decimal("0.99"))
    await ph.run_tick()
    draft = await PhotoImportDraft.objects.aget(id=queued)
    assert (draft.status, draft.error_code, draft.cost_usd) == ("failed", code, 0)

    await VisionUsage.objects.acreate(charity=org, feature="photo_import", model=ph.MODEL, cost_usd=Decimal("0.01"))
    status = (await client.get(ph.url(org, "/status"), headers=auth_headers(lister))).json()
    assert status["ai"]["problem"] == code and status["limits"]["month_spend_usd"] == "1.00"
    refused(await ph.upload(client, org, lister, "list", [ph.photo()]), 429, code)
    refused(await ph.act(client, org, lister, queued, "retry"), 429, code)
    assert claude.requests == [] and not await PhotoImportAccessLog.objects.filter(action="send").aexists()


async def test_reads_that_failed_with_an_unknown_cost_use_up_the_cap_and_the_tries(
    client, org, lister, claude, monkeypatch
):
    draft_id = await ph.read_draft(client, org, lister, ph.error(500), claude)
    for _ in range(conf.settings.max_sends_per_draft - 1):
        assert (await ph.act(client, org, lister, draft_id, "retry")).status_code == 200
        assert await ph.run_tick() == "failed=1"
    refused(await ph.act(client, org, lister, draft_id, "retry"), 409, "error.photo_import.retry_limit")
    assert len(claude.requests) == conf.settings.max_sends_per_draft
    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    assert draft.error_code == "error.vision.provider_unavailable"
    held = [usage.cost_usd async for usage in VisionUsage.objects.filter(charity=org)]
    assert len(held) == 3 and all(cost > Decimal("0.3") for cost in held)

    monkeypatch.setattr(app_settings.ai, "monthly_cap_usd", sum(held))
    refused(await ph.upload(client, org, lister, "list", [ph.photo()]), 429, "error.vision.monthly_cap_reached")
