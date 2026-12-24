"""A child with a child file in the people register. Someone without `orphans.program` (or with it, while the section is
locked) gets the answer an unknown person gives: in the lists, the counts, the aid report, the lookup, the import, the
exports and every write. Someone who holds it on an unlocked sign-in sees the child."""

import uuid
from datetime import date

import pytest
from asgiref.sync import sync_to_async

from apps.beneficiaries.models import Beneficiary, BeneficiaryFeedback, BeneficiaryNote, Distribution
from apps.files.models import CharityFile
from apps.orphans.models import OrphanFile
from tests.child_files import make_file, modules_on, new_household, staff_with
from tests.child_files import url as orphans_url
from tests.conftest import auth_headers
from tests.upload_fixtures import png

pytestmark = pytest.mark.django_db(transaction=True)

CHILD_NUMBER = "TEST-0001"
REGISTER = (
    "beneficiaries.view", "beneficiaries.view_sensitive", "beneficiaries.create", "beneficiaries.edit",
    "beneficiaries.delete", "beneficiaries.change_status", "beneficiaries.distribute", "beneficiaries.feedback",
    "beneficiaries.import", "beneficiaries.export",
)  # fmt: skip


def _url(charity, path: str) -> str:
    return f"/api/v1/charities/{charity.id}{path}"


@pytest.fixture
def worker(charity, make_user):
    """Everything in the people register, nothing of the child files."""
    return staff_with(charity, make_user, "worker@example.org", *REGISTER, "files.view", unlocked=False)


@pytest.fixture
def locked(charity, make_user):
    """Holds `orphans.program`, but the section is locked on this sign-in."""
    return staff_with(charity, make_user, "locked@example.org", *REGISTER, "orphans.program", unlocked=False)


@pytest.fixture
def seer(charity, make_user):
    return staff_with(charity, make_user, "seer@example.org", *REGISTER, "orphans.program", "orphans.edit")


@pytest.fixture
def household(charity):
    modules_on(charity)
    return new_household(charity)


@pytest.fixture
def mother(charity, household):
    return Beneficiary.objects.create(
        charity=charity, household=household, code="B-1", first_name="Mary", last_name="Example",
        date_of_birth=date(1985, 1, 1), community="North", national_id_number="TEST-0002",
    )  # fmt: skip


@pytest.fixture
def child(charity, household, mother):
    """Sara: a person of the household with a child file, an ID number, aid and a complaint of her own."""
    sara = Beneficiary.objects.create(
        charity=charity, household=household, code="B-2", first_name="Sara", last_name="Example",
        date_of_birth=date(2016, 3, 14), community="South", vulnerability="orphan", national_id_number=CHILD_NUMBER,
    )  # fmt: skip
    OrphanFile.objects.create(charity=charity, child=sara, household=household, file_number="CF-000001")
    return sara


@pytest.fixture
def aid(charity, household, mother, child):
    """One record on the mother, one on the household, and the newest and largest one on the child."""
    common = {"charity": charity, "aid_type": "food_parcel", "status": "distributed"}
    own = Distribution.objects.create(**common, beneficiary=mother, value=100, distributed_at=date(2026, 9, 1))
    shared = Distribution.objects.create(**common, household=household, value=50, distributed_at=date(2026, 8, 1))
    hidden = Distribution.objects.create(
        charity=charity, beneficiary=child, household=household, aid_type="cash", value=900, status="distributed",
        distributed_at=date(2026, 11, 1),
    )  # fmt: skip
    return {"own": own, "shared": shared, "hidden": hidden}


async def _get(client, charity, user, path, **params):
    response = await client.get(_url(charity, path), params=params, headers=auth_headers(user))
    assert response.status_code == 200, (path, response.text)
    return response.json()


# ── reads ──


async def test_the_record_is_missing_until_the_section_is_unlocked(client, charity, child, worker, locked, seer):
    path = _url(charity, f"/beneficiaries/{child.id}")
    unknown = await client.get(_url(charity, f"/beneficiaries/{uuid.uuid4()}"), headers=auth_headers(worker))
    for user in (worker, locked):
        answer = await client.get(path, headers=auth_headers(user))
        assert (answer.status_code, answer.text) == (404, unknown.text)
    assert (await client.get(path, headers=auth_headers(seer))).json()["first_name"] == "Sara"


async def test_lists_and_counts_leave_the_child_out(client, charity, household, child, worker, locked, seer):
    async def seen(user):
        listed = await _get(client, charity, user, "/beneficiaries")
        by_number = await _get(client, charity, user, "/beneficiaries", q=CHILD_NUMBER)
        counts = await _get(client, charity, user, "/beneficiary-counts")
        detail = await _get(client, charity, user, f"/households/{household.id}")
        homes = await _get(client, charity, user, "/households")
        return {
            "listed": (listed["count"], sorted(row["first_name"] for row in listed["results"])),
            "by_number": by_number["count"],
            "counts": (counts["individuals"], counts["by_community"], counts["by_vulnerability"]),
            "members": (detail["member_count"], len(detail["members"]), homes["results"][0]["member_count"]),
        }

    hidden = {
        "listed": (1, ["Mary"]),
        "by_number": 0,
        "counts": (1, {"North": 1}, {}),
        "members": (1, 1, 1),
    }
    assert await seen(worker) == hidden
    assert await seen(locked) == hidden
    assert await seen(seer) == {
        "listed": (2, ["Mary", "Sara"]),
        "by_number": 1,
        "counts": (2, {"North": 1, "South": 1}, {"orphan": 1}),
        "members": (2, 2, 2),
    }


async def test_feedback_counts_equal_the_feedback_list(client, charity, mother, child, worker, locked, seer):
    for person, kind in ((mother, "complaint"), (child, "complaint"), (child, "suggestion")):
        await BeneficiaryFeedback.objects.acreate(charity=charity, beneficiary=person, type=kind, message="Text")
    for user, total in ((worker, 1), (locked, 1), (seer, 3)):
        listed = await _get(client, charity, user, "/feedback")
        counts = await _get(client, charity, user, "/feedback-counts")
        assert listed["count"] == len(listed["results"]) == total
        assert counts["total"] == counts["open"] == sum(counts["by_type"].values()) == total
        assert ("Sara" in str(listed)) is (user is seer)


async def test_the_aid_report_equals_the_aid_list(client, charity, aid, worker, locked, seer):
    async def seen(user):
        listed = await _get(client, charity, user, "/distributions")
        report = await _get(client, charity, user, "/beneficiary-reach-report")
        assert report["total_distributions"] == listed["count"] == len(listed["results"])
        assert report["total_value"] == sum(row["value"] for row in listed["results"])
        assert {row["aid_type"] for row in report["by_aid_type"]} == {row["aid_type"] for row in listed["results"]}
        return report

    for user in (worker, locked):
        report = await seen(user)
        assert (report["total_distributions"], report["total_value"]) == (2, 150)
        assert (report["unique_individuals_reached"], report["individuals"]) == (1, 1)
        assert report["value_by_currency"] == [{"currency_code": "", "total": 150.0}]
    report = await seen(seer)
    assert (report["total_distributions"], report["total_value"]) == (3, 1050)
    assert (report["unique_individuals_reached"], report["individuals"]) == (2, 2)


async def test_the_lookups_last_aid_is_not_the_childs(client, charity, aid, worker, locked, seer):
    for user, last in ((worker, "2026-09-01"), (locked, "2026-09-01"), (seer, "2026-11-01")):
        found = await _get(client, charity, user, "/beneficiaries/lookup", q="Mary")
        row = found["results"][0]
        assert (row["last_aid_at"], row["last_aid_type"] == "cash") == (last, user is seer)
        assert row["household_member_count"] == (2 if user is seer else 1)
        by_name = await _get(client, charity, user, "/beneficiaries/lookup", q="Sara")
        assert by_name["count"] == (1 if user is seer else 0)


async def test_the_exports_leave_the_child_out(client, charity, child, worker, seer):
    path = _url(charity, "/beneficiaries/export.csv")
    hidden = await client.get(path, headers=auth_headers(worker))
    assert hidden.status_code == 200 and "Mary" in hidden.text
    assert "Sara" not in hidden.text and CHILD_NUMBER not in hidden.text
    assert "Sara" in (await client.get(path, headers=auth_headers(seer))).text


async def test_the_duplicates_filter_names_no_pair_with_a_hidden_child(client, charity, child, worker, seer):
    await Beneficiary.objects.acreate(charity=charity, code="B-3", first_name="Second", national_id_number=CHILD_NUMBER)
    hidden = await _get(client, charity, worker, "/beneficiaries", possible_duplicates="true")
    assert hidden["count"] == 0
    shown = await _get(client, charity, seer, "/beneficiaries", possible_duplicates="true")
    assert {row["first_name"] for row in shown["results"]} == {"Second", "Sara"}
    second = next(row for row in shown["results"] if row["first_name"] == "Second")
    record = await _get(client, charity, worker, f"/beneficiaries/{second['id']}")
    assert record["possible_duplicate_ids"] == []
    record = await _get(client, charity, seer, f"/beneficiaries/{second['id']}")
    assert record["possible_duplicate_ids"] == [str(child.id)]


# ── the import ──


CSV = (
    f"first name,last name,national id\nSecond,Person,{CHILD_NUMBER}\nThird,Person,TEST-0002\nFourth,Person,TEST-0009\n"
)


async def _preview(client, charity, user):
    files = {"file": ("people.csv", CSV.encode(), "text/csv")}
    response = await client.post(
        _url(charity, "/beneficiaries/import/preview"), files=files, headers=auth_headers(user)
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_the_import_preview_marks_no_row_with_a_hidden_childs_number(
    client, charity, child, worker, locked, seer
):
    for user, marks in ((worker, [False, True, False]), (locked, [False, True, False]), (seer, [True, True, False])):
        preview = await _preview(client, charity, user)
        assert [row["duplicate"] for row in preview["rows"]] == marks
        assert preview["duplicate_count"] == sum(marks) and preview["error_count"] == 0


async def test_the_import_commit_answers_as_for_a_new_number(client, charity, child, worker):
    async def commit(number):
        response = await client.post(
            _url(charity, "/beneficiaries/import/commit"),
            json={"rows": [{"first_name": "Second", "last_name": "Person", "national_id_number": number}]},
            headers=auth_headers(worker),
        )
        return response.status_code, response.json()

    assert await commit(CHILD_NUMBER) == await commit("TEST-0009")
    assert await Beneficiary.objects.filter(charity=charity, first_name="Second").acount() == 2


# ── writes ──


async def test_every_write_on_the_child_answers_as_for_an_unknown_person(client, charity, aid, child, worker, locked):
    note = await BeneficiaryNote.objects.acreate(beneficiary=child, note="Note", created_by=worker)
    feedback = await BeneficiaryFeedback.objects.acreate(charity=charity, beneficiary=child, message="Text")
    missing = uuid.uuid4()
    calls = [
        ("PATCH", "/beneficiaries/{}", child.id, {"community": "East"}),
        ("DELETE", "/beneficiaries/{}", child.id, None),
        ("POST", "/beneficiaries/{}/transition", child.id, {"to_status": "archived", "note": "x"}),
        ("GET", "/beneficiaries/{}/status-log", child.id, None),
        ("GET", "/beneficiaries/{}/notes", child.id, None),
        ("POST", "/beneficiaries/{}/notes", child.id, {"note": "x"}),
        ("PATCH", "/distributions/{}", aid["hidden"].id, {"quantity": 2}),
        ("DELETE", "/distributions/{}", aid["hidden"].id, None),
        ("PATCH", "/feedback/{}", feedback.id, {"status": "resolved"}),
        ("DELETE", "/feedback/{}", feedback.id, None),
    ]
    for user in (worker, locked):
        for method, path, record_id, body in calls:
            kwargs = {"headers": auth_headers(user), **({"json": body} if body is not None else {})}
            real = await client.request(method, _url(charity, path.format(record_id)), **kwargs)
            unknown = await client.request(method, _url(charity, path.format(missing)), **kwargs)
            assert (real.status_code, real.text) == (unknown.status_code, unknown.text), (method, path)
        for path, body in (("/distributions", {"aid_type": "food_parcel"}), ("/feedback", {"message": "x"})):
            answers = [
                await client.post(
                    _url(charity, path), json={**body, "beneficiary_id": str(pk)}, headers=auth_headers(user)
                )
                for pk in (child.id, missing)
            ]
            assert answers[0].status_code == 404 and answers[0].text == answers[1].text
    await child.arefresh_from_db()
    assert (child.community, child.status) == ("South", "registered")
    assert await BeneficiaryNote.objects.filter(id=note.id).aexists()
    assert await Distribution.objects.filter(id=aid["hidden"].id).aexists()
    assert await BeneficiaryFeedback.objects.filter(id=feedback.id).aexists()


async def test_a_child_with_an_open_file_is_archived_only_from_the_programme(client, charity, child, seer):
    path = _url(charity, f"/beneficiaries/{child.id}")
    for method, target, body in (
        ("POST", f"{path}/transition", {"to_status": "archived", "note": "x"}),
        ("PATCH", path, {"status": "archived"}),
        ("DELETE", path, None),
    ):
        refused = await client.request(
            method, target, headers=auth_headers(seer), **({"json": body} if body is not None else {})
        )
        assert refused.status_code == 409 and refused.json()["detail"] == "error.orphans.child_has_file", method
    await OrphanFile.objects.filter(child=child).aupdate(status="exited")
    archived = await client.post(
        f"{path}/transition", json={"to_status": "archived", "note": "x"}, headers=auth_headers(seer)
    )
    assert archived.status_code == 200 and archived.json()["status"] == "archived"


async def test_a_household_with_a_hidden_child_is_kept_with_a_neutral_code(
    client, charity, household, child, worker, seer
):
    path = _url(charity, f"/households/{household.id}")
    neutral = await client.delete(path, headers=auth_headers(worker))
    assert (neutral.status_code, neutral.json()["detail"]) == (409, "error.beneficiaries.household_in_use")
    told = await client.delete(path, headers=auth_headers(seer))
    assert (told.status_code, told.json()["detail"]) == (409, "error.orphans.child_has_file")


# ── signatures, signed lists and files ──


async def _signed_list(client, charity, user, distribution):
    files = {"file": ("list.png", png(), "image/png")}
    return await client.post(
        _url(charity, f"/distributions/{distribution.id}/signed-list"), files=files, headers=auth_headers(user)
    )


async def test_a_signed_list_refusal_says_nothing_about_who_lives_in_a_household(client, charity, aid, worker, seer):
    """Only adults are on the worker's screen in both households; one of them has a hidden child."""
    adults = await sync_to_async(new_household)(charity, "H-2026-0002", "Other Example")
    await Beneficiary.objects.acreate(
        charity=charity, household=adults, first_name="Grown", date_of_birth=date(1980, 1, 1)
    )
    plain = await Distribution.objects.acreate(charity=charity, household=adults, aid_type="food_parcel")
    answers = [await _signed_list(client, charity, worker, row) for row in (aid["shared"], plain)]
    assert {(a.status_code, a.json()["detail"]) for a in answers} == {
        (409, "error.beneficiaries.signed_list_not_allowed")
    }
    # Who sees the children gets the real rule: no list where a child lives, one where only adults do.
    assert (await _signed_list(client, charity, seer, aid["shared"])).status_code == 409
    assert (await _signed_list(client, charity, seer, plain)).status_code == 201
    # A list on one adult's own record is taken from everyone.
    assert (await _signed_list(client, charity, worker, aid["own"])).status_code == 201


async def test_a_signature_link_of_a_childs_aid_opens_only_for_who_sees_the_child(charity, aid, worker, locked, seer):
    from api.beneficiaries.signatures import link_target

    await Distribution.objects.filter(id__in=[aid["hidden"].id, aid["own"].id]).aupdate(signature="signatures/a.png")
    opened = sync_to_async(link_target)
    for user in (worker, locked):
        assert await opened(aid["hidden"].id, user) is None
        assert await opened(aid["own"].id, user) is not None
    assert await opened(aid["hidden"].id, seer) is not None


async def test_files_on_the_childs_record_stay_out_of_the_files_module(
    client, charity, mother, child, worker, make_user
):
    hidden = await CharityFile.objects.acreate(charity=charity, name="child.pdf", beneficiary=child)
    await CharityFile.objects.acreate(charity=charity, name="mother.pdf", beneficiary=mother)
    listed = await _get(client, charity, worker, "/files")
    assert [row["name"] for row in listed["results"]] == ["mother.pdf"] and listed["count"] == 1
    assert (await _get(client, charity, worker, "/files", beneficiary_id=str(child.id)))["results"] == []
    seer = await sync_to_async(staff_with)(
        charity, make_user, "files@example.org", "files.view", "beneficiaries.view", "orphans.program"
    )
    assert (await _get(client, charity, seer, "/files"))["count"] == 2
    assert hidden.is_deleted is False


async def test_a_file_opened_for_a_known_person_hides_them_from_then_on(
    client, charity, household, mother, worker, seer
):
    """The shield follows the file, not how the person came into the register."""
    son = await Beneficiary.objects.acreate(
        charity=charity, household=household, code="B-9", first_name="Adam", date_of_birth=date(2015, 1, 1)
    )
    path = _url(charity, f"/beneficiaries/{son.id}")
    assert (await client.get(path, headers=auth_headers(worker))).status_code == 200
    made = await client.post(
        orphans_url(charity),
        json={"beneficiary_id": str(son.id), "father_status": "deceased", "mother_status": "alive"},
        headers=auth_headers(seer),
    )
    assert made.status_code == 201, made.text
    assert (await client.get(path, headers=auth_headers(worker))).status_code == 404
    assert (await client.get(path, headers=auth_headers(seer))).status_code == 200
    another = await make_file(client, charity, seer, household)
    assert (await _get(client, charity, worker, "/beneficiaries"))["count"] == 1 and another["child_id"]
