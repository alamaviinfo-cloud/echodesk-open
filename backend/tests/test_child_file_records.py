"""What a child's file holds: the documents checklist and its private files, consents, images."""

from datetime import date, timedelta

import pytest
from asgiref.sync import sync_to_async

from apps.beneficiaries.models import Beneficiary
from apps.orphans import checklist
from apps.orphans.models import OrphanAccessLog, OrphanConsent, OrphanFile, OrphanMedia
from tests.child_files import BROTHER, PROGRAM, TEAM, astaff, make_file, modules_on, new_household, send, staff_with
from tests.people import role_of, set_permissions
from tests.upload_fixtures import png

pytestmark = pytest.mark.django_db(transaction=True)

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
CONSENT = {
    "purpose": "image_use", "given_by_type": "custodial_parent", "given_by_name": "Mary Example",
    "child_assent": "given", "method": "signature", "language": "en", "text_version": "v1", "given_on": "2026-11-20",
}  # fmt: skip


@pytest.fixture
def staff(charity, make_user):
    modules_on(charity)
    return staff_with(charity, make_user, "staff@example.org", *TEAM)


@pytest.fixture
def household(charity):
    return new_household(charity)


async def _upload_document(client, charity, user, orphan_id, doc_type: str, content: bytes = PDF, name: str = "a.pdf"):
    files = {"file": (name, content, "application/pdf")}
    return await send(client, "POST", charity, user, f"/{orphan_id}/documents/{doc_type}/file", files=files)


async def _upload_image(client, charity, user, orphan_id, kind: str = "drawing", **meta):
    files = {"file": ("drawing.png", png(), "image/png")}
    return await send(client, "POST", charity, user, f"/{orphan_id}/media", files=files, data={"kind": kind, **meta})


async def _open_link(client, link: str) -> int:
    return (await client.get(link[link.index("/api/v1/") :])).status_code


# ── documents ──


async def test_the_checklist_follows_the_file(client, charity, staff, household):
    made = await make_file(client, charity, staff, household, attends_school=False)
    other = await make_file(client, charity, staff, household, child=BROTHER, father_status="missing")
    base = f"/{made['id']}/documents"

    async def problems(orphan_id=made["id"]) -> dict:
        rows = (await send(client, "GET", charity, staff, f"/{orphan_id}/documents")).json()
        return {row["doc_type"]: row["problem"] for row in rows if row["required"]}

    needed = {"birth_certificate", "caregiver_id", "death_certificate"}
    assert await problems() == dict.fromkeys(needed, "missing")
    assert set(await problems(other["id"])) == needed - {"death_certificate"}
    assert (await _upload_document(client, charity, staff, made["id"], "death_certificate")).status_code == 200
    for doc_type, days in (("birth_certificate", -1), ("caregiver_id", 10)):
        body = {"present": True, "valid_until": (date.today() + timedelta(days=days)).isoformat()}
        assert (await send(client, "PUT", charity, staff, f"{base}/{doc_type}", body)).status_code == 200
    assert await problems() == {"death_certificate": "", "birth_certificate": "expired", "caregiver_id": "expiring"}
    listed = (await send(client, "GET", charity, staff, "/missing-documents")).json()
    named = {row["id"]: {document["doc_type"] for document in row["documents"]} for row in listed}
    assert "death_certificate" not in named[made["id"]] and "birth_certificate" in named[other["id"]]
    backwards = {"issued_on": "2026-02-01", "valid_until": "2026-01-01"}
    assert (await send(client, "PUT", charity, staff, f"{base}/guardianship", backwards)).status_code == 400


async def test_a_document_opens_with_identity_and_the_link_dies_with_the_right(
    client, charity, staff, household, make_user
):
    made = await make_file(client, charity, staff, household)
    base = f"/{made['id']}/documents/death_certificate"
    assert (await _upload_document(client, charity, staff, made["id"], "death_certificate")).status_code == 200
    team = await astaff(charity, make_user, "team@example.org", PROGRAM, "orphans.edit")
    assert (await send(client, "POST", charity, team, f"{base}/open")).status_code == 403
    listed = await send(client, "GET", charity, team, f"/{made['id']}/documents")
    assert listed.status_code == 200 and "/uploads/" not in listed.text and ".pdf" not in listed.text
    opened = await send(client, "POST", charity, staff, f"{base}/open")
    assert opened.status_code == 200
    assert await OrphanAccessLog.objects.filter(orphan_ref=made["id"], action="document").acount() == 1
    link = opened.json()["url"]
    assert await _open_link(client, link) == 200
    # The same link, once its person locks the section or loses the permission.
    await send(client, "DELETE", charity, staff, "/step-up")
    assert await _open_link(client, link) in (403, 404)
    from tests.people import unlock_orphans

    await sync_to_async(unlock_orphans)(staff, charity)
    assert await _open_link(client, link) == 200
    role = await sync_to_async(role_of)(staff, charity)
    await sync_to_async(set_permissions)(role, PROGRAM)
    assert await _open_link(client, link) in (403, 404)


async def test_only_real_documents_are_taken(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    refused = await _upload_document(client, charity, staff, made["id"], "birth_certificate", b"<script></script>")
    assert refused.status_code in (400, 415, 422)
    rows = (await send(client, "GET", charity, staff, f"/{made['id']}/documents")).json()
    assert not any(row["has_file"] for row in rows)


# ── consents ──


@pytest.mark.parametrize(
    ("band", "assent", "holds"),
    [
        ("12_plus", "given", True),
        ("12_plus", "not_asked", False),
        ("12_plus", "informed", False),
        ("7_11", "refused", False),
        ("7_11", "not_asked", True),
        ("under_7", "informed", True),
        ("", "refused", False),
        ("", "not_asked", True),
    ],
)
def test_a_consent_holds_with_the_childs_own_say(band, assent, holds):
    consent = OrphanConsent(
        purpose="registration", given_by_type="custodial_parent", child_assent=assent, child_age_band=band,
        method="signature", given_on=date(2026, 11, 1),
    )  # fmt: skip
    assert checklist.consent_in_force(consent, date(2026, 12, 1)) is holds


def test_a_consent_taken_before_twelve_is_asked_again_at_twelve():
    consent = OrphanConsent(
        purpose="registration", given_by_type="custodial_parent", child_assent="not_asked", child_age_band="7_11",
        method="signature", given_on=date(2024, 1, 1),
    )  # fmt: skip
    birth = date(2014, 6, 1)
    for day, holds in ((date(2026, 5, 31), True), (date(2026, 6, 1), False)):
        assert checklist.consent_in_force(consent, day, birth) is holds
        assert checklist.needs_reask(consent, day, birth) is not holds


async def test_consents_are_recorded_withdrawn_and_never_deleted(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    path = f"/{made['id']}/consents"
    verbal = {**CONSENT, "method": "verbal_witness"}
    refused = await send(client, "POST", charity, staff, path, verbal)
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.orphans.witness_required")
    open_items = (await send(client, "GET", charity, staff, "/open-items")).json()
    assert "registration" in next(item for item in open_items if item["id"] == made["id"])["consents"]
    given = (await send(client, "POST", charity, staff, path, {**CONSENT, "purpose": "registration"})).json()
    assert (given["child_age_band"], given["in_force"]) == ("7_11", True)
    open_items = (await send(client, "GET", charity, staff, "/open-items")).json()
    assert all("registration" not in item["consents"] for item in open_items if item["id"] == made["id"])
    end = f"{path}/{given['id']}/withdraw"
    withdrawn = await send(client, "POST", charity, staff, end, {"reason": "The family asked"})
    assert withdrawn.json()["in_force"] is False
    assert (await send(client, "POST", charity, staff, end, {})).status_code == 409
    assert len((await send(client, "GET", charity, staff, path)).json()) == 1


# ── images ──


async def test_an_image_may_leave_the_file_only_approved_and_with_consent(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    image = await _upload_image(client, charity, staff, made["id"])
    assert image.status_code == 201, image.text
    path = f"/{made['id']}/media/{image.json()['id']}"
    approved = await send(client, "PATCH", charity, staff, path, {"approved": True})
    assert approved.json()["approved"] is True and approved.json()["shareable"] is False
    consent = (await send(client, "POST", charity, staff, f"/{made['id']}/consents", CONSENT)).json()
    linked = await send(client, "PATCH", charity, staff, path, {"consent_id": consent["id"]})
    assert linked.json()["shareable"] is True
    past = {"expires_on": (date.today() - timedelta(days=1)).isoformat()}
    assert (await send(client, "PATCH", charity, staff, path, past)).json()["shareable"] is False
    assert (await send(client, "PATCH", charity, staff, path, {"expires_on": None})).json()["shareable"] is True
    await send(client, "POST", charity, staff, f"/{made['id']}/consents/{consent['id']}/withdraw", {})
    [listed] = (await send(client, "GET", charity, staff, f"/{made['id']}/media")).json()
    assert listed["shareable"] is False


async def test_a_consent_of_another_child_or_purpose_is_refused(client, charity, other_charity, staff, household):
    made = await make_file(client, charity, staff, household)
    sibling = await make_file(client, charity, staff, household, child=BROTHER)
    image = (await _upload_image(client, charity, staff, made["id"])).json()

    def foreign():
        home = new_household(other_charity)
        child = Beneficiary.objects.create(charity=other_charity, household=home, first_name="Foreign")
        orphan = OrphanFile.objects.create(charity=other_charity, child=child, household=home, file_number="CF-1")
        return str(OrphanConsent.objects.create(orphan=orphan, **{**CONSENT, "given_on": date(2026, 1, 1)}).id)

    other = (await send(client, "POST", charity, staff, f"/{sibling['id']}/consents", CONSENT)).json()
    wrong = (
        await send(client, "POST", charity, staff, f"/{made['id']}/consents", {**CONSENT, "purpose": "registration"})
    ).json()
    path = f"/{made['id']}/media/{image['id']}"
    for consent_id, code in (
        (await sync_to_async(foreign)(), "error.isolation.invalid_reference"),
        (other["id"], "error.isolation.invalid_reference"),
        (wrong["id"], "error.orphans.consent_wrong_purpose"),
    ):
        answer = await send(client, "PATCH", charity, staff, path, {"consent_id": consent_id})
        assert (answer.status_code, answer.json()["detail"]) == (400, code)


async def test_the_id_photo_is_one_and_never_shareable(client, charity, staff, household):
    made = await make_file(client, charity, staff, household)
    first = (await _upload_image(client, charity, staff, made["id"], "id_photo")).json()
    second = (await _upload_image(client, charity, staff, made["id"], "id_photo")).json()
    ids = [str(pk) async for pk in OrphanMedia.objects.filter(orphan_id=made["id"]).values_list("id", flat=True)]
    assert ids == [second["id"]] and first["id"] != second["id"]
    refused = await send(client, "PATCH", charity, staff, f"/{made['id']}/media/{second['id']}", {"approved": True})
    assert (refused.status_code, refused.json()["detail"]) == (400, "error.orphans.id_photo_not_shareable")


async def test_an_image_link_serves_only_an_open_section(client, charity, staff, household, make_user):
    made = await make_file(client, charity, staff, household)
    link = (await _upload_image(client, charity, staff, made["id"])).json()["url"]
    assert await _open_link(client, link) == 200
    reader = await astaff(charity, make_user, "reader@example.org", PROGRAM)
    assert (await _upload_image(client, charity, reader, made["id"])).status_code == 403
    await send(client, "DELETE", charity, staff, "/step-up")
    assert await _open_link(client, link) in (403, 404)
