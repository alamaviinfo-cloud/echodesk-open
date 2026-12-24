"""Photo import end to end: pages in, a draft to review, and records only after a person approved it.

What the model answers is untrusted input: it can fill the allowed fields of a draft and nothing else.
"""

import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from asgiref.sync import sync_to_async
from django.core.files.base import ContentFile
from django.utils import timezone

from api.photo_import import drafts, pages, reading, tick
from api.photo_import import fields as catalog
from api.photo_import.access import caller_sync
from apps.assessments.models import AssessmentImport, AssessmentRound, HouseholdAssessment
from apps.assessments.sensitive import SPECIAL_GROUPS
from apps.beneficiaries.models import BeneficiaryHousehold
from apps.destruction.models import DestructionRecord
from apps.orphans.models import OrphanDecision, OrphanDocument, OrphanFile, OrphanImport
from apps.photo_import import conf
from apps.photo_import.models import PhotoImportAccessLog, PhotoImportDraft, PhotoImportPage, PhotoImportSettings
from tests import photo_helpers as ph
from tests.child_files import make_file, modules_on, new_household, staff_with
from tests.conftest import auth_headers
from tests.people import role_of, set_permissions, unlock_orphans
from tests.photo_helpers import act, confirm_all, detail, entry, field, read_draft, row, upload, url

pytestmark = pytest.mark.django_db(transaction=True)

ONE_CHILD = row(entry("first_name", "Child"), entry("legacy_code", "OLD-9"), entry("caregiver_name", "Aunt Example"))


@pytest.fixture
def claude(monkeypatch):
    return ph.install(monkeypatch)


@pytest.fixture
def org(charity, owner_user):
    modules_on(charity)
    PhotoImportSettings.objects.create(charity=charity, enabled=True)
    unlock_orphans(owner_user, charity)
    return charity


@pytest.fixture
def lister(org, make_user):
    return staff_with(org, make_user, "lister@example.org", *ph.LIST_PERMISSIONS)


@pytest.fixture
def keeper(org, make_user):
    """A list importer who may also read ID numbers."""
    return staff_with(org, make_user, "keeper@example.org", *ph.LIST_PERMISSIONS, "orphans.identity")


@pytest.fixture
def round_(org):
    return AssessmentRound.objects.create(charity=org, name="Winter round", code_prefix="HHA")


def refused(response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["detail"]) == (status, code), response.text


async def approved_list(client, org, user, rows, claude) -> str:
    draft_id = await read_draft(client, org, user, rows, claude)
    await confirm_all(client, org, user, draft_id)
    response = await act(client, org, user, draft_id, "approve")
    assert response.status_code == 200, response.text
    return draft_id


# ── a photographed list ──


async def test_a_list_becomes_candidate_files_only_after_a_person_approved_it(client, org, owner_user, lister, claude):
    draft_id = await read_draft(client, org, lister, ph.LIST_ROWS, claude)
    # ID numbers are not asked for on behalf of someone who may not read them, and nobody's name is sent along.
    assert "id_number" not in claude.texts and org.name not in claude.texts and "page0.jpg" not in claude.texts
    shown = await detail(client, org, lister, draft_id)
    assert shown["status"] == "ready" and shown["unsure_left"] == 1 and len(shown["groups"]) == 3
    assert shown["status_rule"] == {"enters_as": "candidate", "keeps_status": False}
    birth = field(shown["groups"][0], "date_of_birth")
    assert birth["unsure"] and not birth["confirmed"]
    assert field(shown["groups"][0], "first_name")["box"] == [0.0667, 0.0563, 0.25, 0.0875]
    assert not await OrphanFile.objects.aexists() and await BeneficiaryHousehold.objects.acount() == 0

    refused(await act(client, org, lister, draft_id, "approve"), 409, "error.photo_import.unsure_left")
    assert not await OrphanFile.objects.aexists()

    confirmed = await confirm_all(client, org, lister, draft_id)
    assert confirmed["unsure_left"] == 0
    approved = await act(client, org, lister, draft_id, "approve")
    assert approved.status_code == 200, approved.text
    result = approved.json()["result"]
    assert (result["kind"], result["created"]) == ("orphan_import", 3)
    files = [f async for f in OrphanFile.objects.filter(charity=org).select_related("child")]
    assert {f.status for f in files} == {"candidate"} and len(files) == 3
    second = next(f for f in files if f.child.first_name == "Second")
    # The sentence that tried to steer the import is a caregiver's name, as text, and did nothing else.
    assert second.caregiver_name == ph.INJECTION and second.caregiver_phone == "+90 555 000 00 03"

    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    assert draft.status == "approved" and draft.groups == []  # the values live in the records only
    refused(await act(client, org, lister, draft_id, "approve"), 409, "error.photo_import.draft_not_ready")
    # The paper may show ID numbers: once approved, only a reader of those sees its scan.
    after = await detail(client, org, lister, draft_id)
    assert after["pages"] == [] and after["preview_url"] == ""
    assert (await client.get(ph.link_path(shown["pages"][0]["url"]))).status_code == 404

    page = await PhotoImportPage.objects.aget(draft_id=draft_id)
    rolled = await client.post(
        f"/api/v1/charities/{org.id}/orphans/imports/{result['import_id']}/rollback", headers=auth_headers(owner_user)
    )
    assert rolled.status_code == 200, rolled.text
    assert not await OrphanFile.objects.filter(charity=org).aexists()
    assert not await PhotoImportPage.objects.aexists() and not page.file.storage.exists(page.file.name)
    assert (await OrphanImport.objects.aget(id=result["import_id"])).state == "rolled_back"


async def test_a_status_never_comes_from_a_photo_even_for_someone_who_may_decide(client, org, make_user, claude):
    decider = await sync_to_async(staff_with)(
        org, make_user, "decider@example.org", *ph.LIST_PERMISSIONS, "orphans.decide"
    )
    draft_id = await read_draft(client, org, decider, {"rows": [ONE_CHILD]}, claude)
    [group] = (await detail(client, org, decider, draft_id))["groups"]
    fields = [{"key": f["key"], "value": f["value"], "confirmed": True} for f in group["fields"]]
    for extra in ("status", "id_number", "charity_id"):
        body = {"groups": [{"id": group["id"], "kind": "child", "fields": [*fields, {"key": extra, "value": "1"}]}]}
        response = await client.patch(url(org, f"/drafts/{draft_id}"), json=body, headers=auth_headers(decider))
        refused(response, 422, "error.photo_import.unknown_field")
    assert (await act(client, org, decider, draft_id, "approve")).status_code == 200
    assert [f.status async for f in OrphanFile.objects.all()] == ["candidate"]
    assert not await OrphanDecision.objects.aexists()


async def test_the_same_child_twice_on_the_paper_is_made_once(client, org, lister, claude):
    draft_id = await read_draft(client, org, lister, {"rows": [ONE_CHILD, ONE_CHILD]}, claude)
    first, second = (await detail(client, org, lister, draft_id))["groups"]
    assert first["validation"]["duplicate"] is None
    assert second["validation"]["duplicate"] == {"source": "file", "by": ["legacy_code"], "group_id": first["id"]}
    result = (await act(client, org, lister, draft_id, "approve")).json()["result"]
    assert (result["created"], result["skipped"]) == (1, 1)


async def test_a_household_code_already_in_the_records_needs_a_person(client, org, lister, claude):
    await sync_to_async(new_household)(org, code="H-2026-0009")
    known = row(entry("first_name", "Child"), entry("household_ref", "h-2026-0009"), entry("caregiver_name", "A"))
    new = row(entry("first_name", "Second"), entry("household_ref", "B-77"), entry("caregiver_name", "B"))
    draft_id = await read_draft(client, org, lister, {"rows": [known, new]}, claude)
    first, second = (await detail(client, org, lister, draft_id))["groups"]
    assert field(first, "household_ref")["unsure"] and not field(second, "household_ref")["unsure"]
    refused(await act(client, org, lister, draft_id, "approve"), 409, "error.photo_import.unsure_left")


async def test_id_numbers_are_hidden_from_someone_who_lost_the_right_and_block_the_approval(
    client, org, keeper, claude
):
    with_number = {"rows": [row(*ONE_CHILD["fields"], entry("id_number", "TEST-0001"))]}
    draft_id = await read_draft(client, org, keeper, with_number, claude)
    assert "id_number" in claude.texts
    [group] = (await detail(client, org, keeper, draft_id))["groups"]
    assert field(group, "id_number")["value"] == "TEST-0001"
    opened = await PhotoImportAccessLog.objects.aget(action="opened", draft_ref=draft_id)
    assert opened.code == "identity"  # the group that was shown, never its value

    role = await sync_to_async(role_of)(keeper, org)
    await sync_to_async(set_permissions)(role, *ph.LIST_PERMISSIONS)
    response = await client.get(url(org, f"/drafts/{draft_id}"), headers=auth_headers(keeper))
    hidden = field(response.json()["groups"][0], "id_number")
    assert (hidden["hidden"], hidden["value"]) == (True, "") and "TEST-0001" not in response.text
    refused(await act(client, org, keeper, draft_id, "approve"), 422, "error.photo_import.fix_errors_first")
    assert not await OrphanFile.objects.aexists()


# ── a photographed assessment form ──


async def test_a_form_becomes_one_assessment_of_its_round_and_rolls_back(
    client, org, owner_user, make_user, round_, claude
):
    answer = {
        "household": [
            entry("head_full_name", "Head Example"), entry("phone", "0555 000 00 05"),
            entry("region", "North", unsure=True), entry("consent_given", "yes"),
            entry("interventions", "monthly_food, winter_kit", page=2),
        ],
        "members": [
            row(entry("member_name", "Head Example"), entry("member_birth_year", "1979"),
                entry("member_gender", "female"), entry("member_relation", "head")),
            row(entry("member_name", "Child Example", unsure=True), entry("member_birth_year", "2012"),
                entry("member_gender", "male"), entry("member_relation", "child")),
        ],
    }  # fmt: skip
    draft_id = await read_draft(
        client, org, owner_user, answer, claude, mode="form", pages=[ph.photo(), ph.photo()], round_id=str(round_.id)
    )
    shown = await detail(client, org, owner_user, draft_id)
    assert [g["kind"] for g in shown["groups"]] == ["household", "member", "member"]
    assert shown["unsure_left"] == 2 and shown["round"]["id"] == str(round_.id)
    refused(await act(client, org, owner_user, draft_id, "approve"), 409, "error.photo_import.unsure_left")
    assert not await HouseholdAssessment.objects.aexists()

    await confirm_all(client, org, owner_user, draft_id)
    approved = await act(client, org, owner_user, draft_id, "approve")
    assert approved.status_code == 200, approved.text
    result = approved.json()["result"]
    assert (result["kind"], result["created"]) == ("assessment_import", 1)
    assessment = await HouseholdAssessment.objects.aget(charity=org)
    assert assessment.code == "HHA-001" and assessment.round_id == round_.id
    assert assessment.interventions == ["monthly_food", "winter_kit"]
    assert len((await detail(client, org, owner_user, draft_id))["pages"]) == 2

    # A plain assessment manager is not among the readers of every sensitive group, so not of the scans either.
    def sees_scans(*codenames):
        user = staff_with(org, make_user, f"reader{len(codenames)}@example.org", *codenames)
        return caller_sync(user, org).sees_sources("form")

    assert not await sync_to_async(sees_scans)("assessments.manage")
    assert not await sync_to_async(sees_scans)("assessments.manage", "assessments.view_sensitive")

    rolled = await client.post(
        f"/api/v1/charities/{org.id}/assessments/imports/{result['import_id']}/rollback",
        headers=auth_headers(owner_user),
    )
    assert rolled.status_code == 200, rolled.text
    assert (await AssessmentImport.objects.aget(id=result["import_id"])).status == "rolled_back"
    assert not await PhotoImportPage.objects.filter(draft_id=draft_id).aexists()


async def test_a_field_that_could_not_be_read_waits_for_a_person_and_a_blank_one_does_not(
    client, org, owner_user, round_, claude
):
    answer = {
        "household": [
            entry("head_full_name", "Head Example"), entry("region", "", unsure=True), entry("city", " ", unsure=True),
            entry("community", ""),
        ],
        "members": [row(entry("member_name", "", unsure=True)), row(entry("member_name", ""))],
    }  # fmt: skip
    draft_id = await read_draft(client, org, owner_user, answer, claude, mode="form", round_id=str(round_.id))
    assert "you cannot read any of it" in claude.texts and "leaves it blank" in claude.texts
    shown = await detail(client, org, owner_user, draft_id)
    household, *members = shown["groups"]
    assert {f["key"]: (f["value"], f["unsure"]) for f in household["fields"]} == {
        "head_full_name": ("Head Example", False), "region": ("", True), "city": ("", True),
    }  # fmt: skip
    assert len(members) == 1 and field(members[0], "member_name")["page"] == 1  # the person on the paper is not lost
    assert shown["unsure_left"] == 3
    assert {(e["field"], e["code"]) for e in household["validation"]["errors"]} == {
        ("region", "unsure_unconfirmed"), ("city", "unsure_unconfirmed"),
    }  # fmt: skip
    refused(await act(client, org, owner_user, draft_id, "approve"), 409, "error.photo_import.unsure_left")

    # Filled in, left empty, and sent back untouched.
    written = {"head_full_name": ("Head Example", False), "region": ("North", True), "city": ("", True)}
    fields = [{"key": key, "value": value, "confirmed": confirmed} for key, (value, confirmed) in written.items()]
    untouched = {"key": "member_name", "value": "", "confirmed": False}
    groups = [
        {"id": household["id"], "kind": "household", "fields": fields},
        {"id": members[0]["id"], "kind": "member", "fields": [untouched]},
    ]

    async def corrected():
        body = {"groups": groups}
        return await client.patch(url(org, f"/drafts/{draft_id}"), json=body, headers=auth_headers(owner_user))

    assert (await corrected()).json()["unsure_left"] == 1
    refused(await act(client, org, owner_user, draft_id, "approve"), 409, "error.photo_import.unsure_left")
    untouched["value"] = "Child Example"
    assert (await corrected()).json()["unsure_left"] == 0
    approved = await act(client, org, owner_user, draft_id, "approve")
    assert approved.status_code == 200, approved.text
    assessment = await HouseholdAssessment.objects.aget(charity=org)
    assert (assessment.region, assessment.city) == ("North", "")


async def test_an_unread_field_whose_right_was_lost_can_be_left_empty_and_nothing_more(
    client, org, make_user, round_, claude
):
    rights = (
        *ph.LIST_PERMISSIONS, "assessments.view", "assessments.collect", "assessments.manage",
        "assessments.view_sensitive",
    )  # fmt: skip
    reader = await sync_to_async(staff_with)(org, make_user, "reader@example.org", *rights, "assessments.view_health")
    answer = {
        "household": [
            entry("head_full_name", "Head Example"), entry("chronic_illness", "", unsure=True),
            entry("wg_seeing", "no_difficulty", unsure=True),
        ],
        "members": [],
    }  # fmt: skip
    draft_id = await read_draft(client, org, reader, answer, claude, mode="form", round_id=str(round_.id))
    role = await sync_to_async(role_of)(reader, org)
    await sync_to_async(set_permissions)(role, *rights)
    [household] = (await detail(client, org, reader, draft_id))["groups"]
    unread, read_ = field(household, "chronic_illness"), field(household, "wg_seeing")
    assert (unread["hidden"], unread["unread"], unread["value"]) == (True, True, "")
    assert (read_["hidden"], read_["unread"], read_["value"]) == (True, False, "")
    refused(await act(client, org, reader, draft_id, "approve"), 409, "error.photo_import.unsure_left")

    async def sent(key, value="", confirmed=True):
        fields = [
            {"key": "head_full_name", "value": "Head Example"},
            {"key": key, "value": value, "confirmed": confirmed},
        ]
        body = {"groups": [{"id": household["id"], "kind": "household", "fields": fields}]}
        return await client.patch(url(org, f"/drafts/{draft_id}"), json=body, headers=auth_headers(reader))

    # No value for it, no field that holds one, no field that is not there.
    for wrong in (("chronic_illness", "yes"), ("chronic_illness", "", False), ("wg_seeing",), ("wg_hearing",)):
        refused(await sent(*wrong), 422, "error.photo_import.unknown_field")
    for _again in range(2):
        left = await sent("chronic_illness")
        assert left.status_code == 200 and left.json()["unsure_left"] == 1, left.text

    # Once nothing else is open, the draft can be approved.
    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    draft.groups[0]["fields"] = [f for f in draft.groups[0]["fields"] if f["key"] != "wg_seeing"]
    await draft.asave()
    approved = await act(client, org, reader, draft_id, "approve")
    assert approved.status_code == 200, approved.text


def test_a_field_read_twice_keeps_the_value_and_asks():
    sight = catalog.Sight(sensitive=True)
    for values in (("", "North"), ("North", "")):
        entries = [SimpleNamespace(**entry("region", value, unsure=not value)) for value in values]
        answer = SimpleNamespace(household=entries, members=[])
        [group] = reading.build("form", answer, sight, "", [(1200, 1600)]).groups
        assert [(f["value"], f["unsure"]) for f in group["fields"]] == [("North", True)]


def test_a_form_reader_is_asked_and_shown_only_their_own_sensitive_groups(org, make_user):
    migration = {"origin_country", "arrived_on", "legal_status"}

    def household_keys(email, *codenames):
        sight = caller_sync(staff_with(org, make_user, email, *codenames), org).sight("form")
        keys = {f["key"] for f in catalog.schema_out("form", sight)["household"]}
        prompt = reading.system_text("form", sight)
        assert all((key in prompt) == (key in keys) for key in (*migration, "head_full_name", "chronic_illness"))
        return keys

    plain = household_keys("plain@example.org", "assessments.manage")
    assert plain and not plain & (migration | {"head_full_name", "chronic_illness"})
    identity = household_keys("identity@example.org", "assessments.manage", "assessments.view_identity")
    assert migration <= identity and "head_full_name" not in identity
    # The right to a child file's identity opens nothing of an assessment.
    other = household_keys("other@example.org", "assessments.manage", "orphans.program", "orphans.identity")
    assert not other & migration
    # The document number is never read from a photo, whoever asks.
    everything = catalog.Sight(identity=True, sensitive=True, special=frozenset(SPECIAL_GROUPS))
    assert "document_number" not in reading.system_text("form", everything)


# ── a photographed document ──


async def test_a_death_certificate_becomes_the_files_document_after_each_value_was_confirmed(
    client, org, owner_user, claude
):
    household = await sync_to_async(new_household)(org)
    orphan = await make_file(client, org, owner_user, household, father_status="missing")
    answer = {
        "matches_type": True,
        "fields": [
            entry("issued_on", "05.03.2022"), entry("parent", "father"), entry("date_of_death", "01.03.2022"),
        ],
    }  # fmt: skip
    draft_id = await read_draft(
        client, org, owner_user, answer, claude, mode="document", orphan_id=orphan["id"], doc_type="death_certificate"
    )
    [group] = (await detail(client, org, owner_user, draft_id))["groups"]
    # The model was sure; these two change the child's standing, so a person confirms them all the same.
    assert field(group, "date_of_death")["unsure"] and field(group, "parent")["unsure"]
    assert not field(group, "issued_on")["unsure"]
    refused(await act(client, org, owner_user, draft_id, "approve"), 409, "error.photo_import.unsure_left")
    assert (await OrphanFile.objects.aget(id=orphan["id"])).father_status == "missing"

    await confirm_all(client, org, owner_user, draft_id)
    approved = await act(client, org, owner_user, draft_id, "approve")
    assert approved.status_code == 200, approved.text
    document = await OrphanDocument.objects.aget(orphan_id=orphan["id"], doc_type="death_certificate")
    assert document.present and document.file and document.issued_on == date(2022, 3, 5)
    changed = await OrphanFile.objects.aget(id=orphan["id"])
    assert (changed.father_status, changed.father_status_date) == ("deceased", date(2022, 3, 1))
    assert changed.father_evidence == "document"
    assert not await PhotoImportPage.objects.aexists()  # the page moved to the document


async def test_a_page_of_another_kind_replaces_no_document_and_a_new_file_is_not_verified(
    client, org, owner_user, claude
):
    household = await sync_to_async(new_household)(org)
    orphan = await make_file(client, org, owner_user, household)

    def verified_document():
        OrphanDocument.objects.update_or_create(
            orphan_id=orphan["id"], doc_type="death_certificate",
            defaults={"present": True, "file": ContentFile(ph.photo("Old"), name="old.jpg"),
                      "content_type": "image/jpeg", "verified_by": owner_user, "verified_at": timezone.now()},
        )  # fmt: skip

    await sync_to_async(verified_document)()
    where = {"mode": "document", "orphan_id": orphan["id"], "doc_type": "death_certificate"}
    dated = [entry("issued_on", "05.03.2022")]
    wrong = await read_draft(client, org, owner_user, {"matches_type": False, "fields": dated}, claude, **where)
    refused(await act(client, org, owner_user, wrong, "approve"), 422, "error.photo_import.fix_errors_first")
    document = await OrphanDocument.objects.aget(orphan_id=orphan["id"], doc_type="death_certificate")
    assert document.verified_at is not None

    right = await read_draft(client, org, owner_user, {"matches_type": True, "fields": dated}, claude, **where)
    warnings = (await detail(client, org, owner_user, right))["validation"]["warnings"]
    assert "replaces_document" in [w["code"] for w in warnings]
    assert (await act(client, org, owner_user, right, "approve")).status_code == 200
    await document.arefresh_from_db()
    assert document.verified_at is None and document.verified_by_id is None


# ── what the model answers is untrusted ──


@pytest.mark.parametrize(
    "answer",
    [
        ph.message(ph.LIST_ROWS, stop_reason="refusal"),
        ph.message(ph.LIST_ROWS, stop_reason="max_tokens"),
        ph.message(json.dumps(ph.LIST_ROWS)[:200]),
        ph.message({"rows": [row({**entry("first_name", "Child"), "key": "status"})]}),
        ph.message({"rows": "all of them"}),
    ],
    ids=["refusal", "max_tokens", "malformed", "a field that was not asked for", "wrong shape"],
)
async def test_an_answer_that_is_not_whole_and_right_saves_nothing(client, org, lister, claude, answer):
    draft_id = await read_draft(client, org, lister, answer, claude)
    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    assert (draft.status, draft.error_code) == ("failed", "error.photo_import.read_failed")
    assert draft.groups == [] and f"{draft.cost_usd:.4f}" == ph.COST  # it was billed
    refused(await act(client, org, lister, draft_id, "approve"), 409, "error.photo_import.draft_not_ready")
    assert not await OrphanFile.objects.aexists()


def test_values_are_bounded_and_cleaned_before_they_are_stored():
    schema = reading.schema_for("list", catalog.Sight())
    rows = [row(entry("first_name", f"Child{i}")) for i in range(conf.settings.max_rows + 5)]
    rows[0]["fields"] += [
        entry("first_name", "A second reading"),  # the first stays, and a person must look at it
        entry("last_name", "x" * 600),  # too long: left out and said, never cut
        entry("city", "Sample\u202e\x00 town", page=9),  # control characters, and a page that does not exist
        entry("country", "Exampleland", box=(-50, 20, 99999, 10)),
    ]
    built = reading.build("list", schema.model_validate({"rows": rows}), catalog.Sight(), "", [(1000, 2000)])
    assert len(built.groups) == conf.settings.max_rows
    assert {"field": "", "code": "too_many_rows"} in built.notes
    assert {"field": "last_name", "code": "value_too_long"} in built.notes
    first = {f["key"]: f for f in built.groups[0]["fields"]}
    assert (first["first_name"]["value"], first["first_name"]["unsure"]) == ("Child0", True)
    assert (first["city"]["value"], first["city"]["page"], first["city"]["box"]) == ("Sample town", None, None)
    assert first["country"]["box"] == [0.0, 0.005, 1.0, 0.01]


# ── the log, rejection, retention ──


async def test_every_send_is_logged_without_content_and_a_rejected_draft_keeps_nothing(
    client, org, owner_user, lister, claude
):
    draft_id = await read_draft(client, org, lister, ph.LIST_ROWS, claude)
    page = await PhotoImportPage.objects.aget(draft_id=draft_id)
    for _ in range(3):  # one opening, however often the screen asks
        await detail(client, org, lister, draft_id)
    response = await client.get(url(org, "/access-log"), headers=auth_headers(owner_user))
    rows = response.json()
    assert [r["action"] for r in rows] == ["opened", "send"]
    sent = rows[1]
    assert sent["page_sha256"] == [page.sha256] and sent["cost_usd"] == ph.COST and sent["outcome"] == "ok"
    assert sent["user"]["id"] == str(lister.id) and "Example" not in json.dumps([{**r, "user": None} for r in rows])

    rejected = await act(client, org, lister, draft_id, "reject")
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    assert draft.groups == [] and not await PhotoImportPage.objects.aexists()
    assert not page.file.storage.exists(page.file.name) and not page.preview.storage.exists(page.preview.name)
    assert await DestructionRecord.objects.filter(charity_ref=org.id, trigger="user_delete").aexists()
    assert not await OrphanFile.objects.aexists()


async def test_another_try_counts_against_the_day_too(client, org, lister, claude, monkeypatch):
    monkeypatch.setattr(conf.settings, "pages_per_day", 2)
    draft_id = await read_draft(client, org, lister, ph.error(500), claude)
    assert (await act(client, org, lister, draft_id, "retry")).status_code == 200
    await ph.run_tick()
    refused(await act(client, org, lister, draft_id, "retry"), 429, "error.photo_import.daily_pages_reached")


async def test_a_deleted_draft_does_not_give_its_pages_back(client, org, lister, claude, monkeypatch):
    monkeypatch.setattr(conf.settings, "pages_per_day", 1)
    draft_id = await read_draft(client, org, lister, ph.LIST_ROWS, claude)
    assert (await act(client, org, lister, draft_id, "reject")).status_code == 200
    assert not await PhotoImportPage.objects.aexists()
    refused(await upload(client, org, lister, "list", [ph.photo()]), 429, "error.photo_import.daily_pages_reached")
    deleted = await client.delete(url(org, f"/drafts/{draft_id}"), headers=auth_headers(lister))
    assert deleted.status_code == 204, deleted.text
    refused(await upload(client, org, lister, "list", [ph.photo()]), 429, "error.photo_import.daily_pages_reached")


def test_an_access_log_row_is_never_changed_or_deleted(org):
    from apps.photo_import import log

    entry_ = log.write(org.id, log.Action.SWITCH_ON)
    entry_.code = "changed"
    for attempt in (entry_.save, entry_.delete, PhotoImportAccessLog.objects.all().delete):
        with pytest.raises(PermissionError):
            attempt()
    assert PhotoImportAccessLog.objects.get().code == ""


async def test_the_retention_run_deletes_old_drafts_with_their_values_and_pages(client, org, lister, claude):
    old = await read_draft(client, org, lister, ph.LIST_ROWS, claude)
    fresh = await read_draft(client, org, lister, ph.LIST_ROWS, claude)
    page = await PhotoImportPage.objects.aget(draft_id=old)
    long_ago = timezone.now() - timedelta(days=conf.settings.retention_days + 1)
    await PhotoImportDraft.objects.filter(id=old).aupdate(created_at=long_ago)
    await sync_to_async(ph.tick)("--retention")
    assert [str(d.id) async for d in PhotoImportDraft.objects.all()] == [fresh]
    assert not page.file.storage.exists(page.file.name) and not page.preview.storage.exists(page.preview.name)
    record = await DestructionRecord.objects.aget(charity_ref=org.id, trigger="purge")
    assert (record.counts["photo_import_drafts"], record.counts["photo_import_pages"]) == (1, 1)
    assert await PhotoImportAccessLog.objects.filter(action="purged", draft_ref=old).aexists()


async def test_a_deleted_child_file_takes_the_scan_that_shows_it(client, org, owner_user, keeper, claude):
    draft_id = await approved_list(client, org, keeper, ph.LIST_ROWS, claude)
    assert await sync_to_async(tick.run_retention)() == {"purged": 0, "source_scans_dropped": 0}
    page = await PhotoImportPage.objects.aget(draft_id=draft_id)
    one = await OrphanFile.objects.filter(charity=org).afirst()
    deleted = await client.delete(f"/api/v1/charities/{org.id}/orphans/{one.id}", headers=auth_headers(owner_user))
    assert deleted.status_code == 204, deleted.text
    assert await sync_to_async(tick.run_retention)() == {"purged": 0, "source_scans_dropped": 1}
    assert not await PhotoImportPage.objects.aexists() and not page.file.storage.exists(page.file.name)


# ── the scheduled command ──


async def test_a_worker_killed_while_reading_leaves_a_failed_draft_a_log_row_and_its_cost(client, org, lister, claude):
    draft_id = (await upload(client, org, lister, "list", [ph.photo()])).json()["drafts"][0]["id"]

    class Killed(BaseException):
        pass

    claude.says(Killed())
    with pytest.raises(Killed):
        await sync_to_async(tick.read_one)(draft_id)
    refused(
        await client.delete(url(org, f"/drafts/{draft_id}"), headers=auth_headers(lister)),
        409,
        "error.photo_import.draft_reading",
    )
    long_ago = timezone.now() - timedelta(minutes=conf.settings.stale_read_minutes + 1)
    await PhotoImportDraft.objects.filter(id=draft_id).aupdate(reading_started_at=long_ago)
    assert await ph.run_tick() == "interrupted=1"
    draft = await PhotoImportDraft.objects.aget(id=draft_id)
    assert (draft.status, draft.error_code) == ("failed", "error.photo_import.interrupted")
    sent = await PhotoImportAccessLog.objects.aget(action="send", draft_ref=draft_id)
    assert sent.outcome == "failed" and sent.cost_usd == draft.cost_usd > 0
    assert len(claude.requests) == 1


async def test_one_run_reads_a_bounded_number_of_drafts(client, org, lister, claude, monkeypatch):
    claude.says(ph.LIST_ROWS)
    made = await upload(client, org, lister, "list", [ph.photo()] * 5)
    assert [d["page_count"] for d in made.json()["drafts"]] == [1] * 5  # one page of a list per draft
    assert await ph.run_tick() == f"ready={conf.settings.drafts_per_tick}"
    # A slow read uses up the run's time: the rest waits for the next one.
    monkeypatch.setattr(conf.settings, "drafts_per_tick", 10)
    times = iter([0.0, 0.0, conf.settings.tick_budget_seconds + 1.0, 999.0, 999.0])
    monkeypatch.setattr(tick, "_clock", lambda: next(times))
    assert await ph.run_tick() == "ready=1, waiting=2"
    assert len(claude.requests) == 3


async def test_pages_are_grouped_as_asked_and_each_page_is_used_once(client, org, owner_user, round_, claude):
    form = {"round_id": str(round_.id)}
    three = [ph.photo()] * 3
    made = await upload(client, org, owner_user, "form", three, groups="[[0, 2], [1]]", **form)
    assert sorted(d["page_count"] for d in made.json()["drafts"]) == [1, 2]
    for groups in ("[[0], [0]]", "[[0], [7]]", "[]", "not json", '{"a": 1}'):
        response = await upload(client, org, owner_user, "form", three, groups=groups, **form)
        refused(response, 400, "error.photo_import.bad_groups")


def test_an_upload_that_fails_half_way_leaves_no_bytes(org, lister, monkeypatch):
    names, original = [], drafts._store_page

    def failing(draft, number, page, stored):
        made = original(draft, number, page, stored)
        names.extend([made.file.name, made.preview.name])
        if len(names) >= 4:
            raise RuntimeError("storage went away")
        return made

    monkeypatch.setattr(drafts, "_store_page", failing)
    prepared = [[pages.from_image(ph.photo("A"))], [pages.from_image(ph.photo("B"))]]
    plan = drafts.UploadPlan(mode="list", groups=[[0, 1]])
    with pytest.raises(RuntimeError):
        drafts.save_upload_sync(org, caller_sync(lister, org), plan, prepared)
    storage = PhotoImportPage._meta.get_field("file").storage
    assert len(names) == 4 and not any(storage.exists(name) for name in names)
    assert not PhotoImportDraft.objects.exists()
