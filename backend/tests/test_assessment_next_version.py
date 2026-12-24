"""A new version of a household assessment, saved by someone who is not told which person of the register each row is.
Every person keeps one record, and what is typed over the row of a child with a file is answered like the same thing
typed over anybody else's row."""

import uuid
from datetime import date

import pytest
from asgiref.sync import sync_to_async

from api.assessments.continuing import Fit, fit
from apps.assessments.models import AssessmentMember, HouseholdAssessment
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans.models import OrphanFile
from tests.assessment_forms import (
    ADAM,
    HEADER,
    MARY,
    SARA,
    commit,
    form,
    make_round,
    next_version,
    read,
    save,
    saved,
    sheet,
    url,
)
from tests.child_files import modules_on, new_household, staff_with
from tests.conftest import auth_headers
from tests.test_hidden_child_assessments import ASSESSOR, PERSONAL

pytestmark = pytest.mark.django_db(transaction=True)

WRITTEN = ("given_name", "family_name", "birth_year", "gender", "relation")
NOT_HERE = "error.assessments.member_not_in_household"


@pytest.fixture
def worker(charity, make_user):
    """Sees every group of an assessment, nothing of the child files."""
    return staff_with(charity, make_user, "worker@example.org", *ASSESSOR, unlocked=False)


@pytest.fixture
def seer(charity, make_user):
    return staff_with(charity, make_user, "seer@example.org", *ASSESSOR, "orphans.program")


@pytest.fixture
def household(charity):
    modules_on(charity)
    return new_household(charity, phone="+90 555 000 00 01")


@pytest.fixture
def children(charity, household) -> list[str]:
    """Sara, who has a child file, and Adam, who has none: [her id, his id]."""
    sara, adam = (
        Beneficiary.objects.create(
            charity=charity, household=household, code=f"B-{born}", first_name=given, last_name="Example",
            date_of_birth=date(born, 5, 5), gender=gender,
        )
        for given, born, gender in (("Sara", 2015, "female"), ("Adam", 2018, "male"))
    )  # fmt: skip
    OrphanFile.objects.create(charity=charity, child=sara, household=household, file_number="CF-000001")
    return [str(sara.id), str(adam.id)]


@pytest.fixture
async def first(client, charity, household, children, seer) -> dict:
    """Mary, Sara and Adam, each linked, as someone who sees the child saved them."""
    r = await make_round(client, charity, seer)
    made = await saved(client, charity, seer, form(r["id"], household_id=household.id, members=[MARY, SARA, ADAM]))
    assert await _links(made["id"]) == [made["members"][0]["beneficiary_id"], *children]
    return made


@pytest.fixture
async def respelled(client, charity, first, children, seer) -> dict:
    """The newest version writes both children with other names than the register, and has a third row that waits because
    of Sara alone."""
    rows = [
        {**SARA, "given_name": "Selma", "family_name": "Other", "beneficiary_id": children[0]},
        {**ADAM, "given_name": "Omar", "family_name": "Other", "beneficiary_id": children[1]},
        {**SARA, "family_name": "Near", "birth_year": 2016},
    ]
    made = await saved(client, charity, seer, next_version(first, first["round"]["id"], members=rows))
    assert await _links(made["id"]) == [*children, None]
    return made


async def _links(assessment_id) -> list:
    rows = AssessmentMember.objects.filter(assessment_id=assessment_id).order_by("position")
    return [str(pk) if pk else None async for pk in rows.values_list("beneficiary_id", flat=True)]


async def _people(charity) -> int:
    return await Beneficiary.objects.filter(charity=charity).acount()


def _state(row) -> dict:
    """What an answer says of a row beyond what was typed into it."""
    return {key: value for key, value in row.items() if key not in PERSONAL}


async def _refilled(client, charity, user, version_id, *, naming_rows: bool = True) -> list[dict]:
    """The rows as the form sends them back; an older form does not name the rows it was filled from."""
    seen = await read(client, charity, user, f"/assessments/{version_id}")
    return [
        {**{name: m[name] for name in WRITTEN}, **({"previous_member_id": m["id"]} if naming_rows else {})}
        for m in seen["members"]
    ]


async def _sent(client, charity, user, before: dict, rows: list[dict], *, phone: bool) -> str:
    body = next_version(before, before["round"]["id"], members=rows)
    if not phone:
        return (await saved(client, charity, user, body))["id"]
    item = {**body, "client_uuid": str(uuid.uuid4())}
    sent = await client.post(url(charity, "/assessments/sync"), json={"items": [item]}, headers=auth_headers(user))
    [answer] = sent.json()["results"]
    assert set(answer) == {"client_uuid", "status", "id", "code"} and answer["status"] == "created"
    return answer["id"]


async def _undone(client, charity, user, version_id, kept: set) -> None:
    """The newest version and the people it made, taken back."""
    gone = await client.delete(url(charity, f"/assessments/{version_id}"), headers=auth_headers(user))
    assert gone.status_code == 204, gone.text
    await Beneficiary.objects.filter(charity=charity).exclude(id__in=kept).adelete()


# ── nobody gets a second record ──


@pytest.mark.parametrize("phone", [False, True])
@pytest.mark.parametrize("naming_rows", [True, False])
async def test_a_new_version_keeps_the_people_its_saver_is_not_told(
    client, charity, respelled, children, worker, naming_rows, phone
):
    before = await _people(charity)
    rows = await _refilled(client, charity, worker, respelled["id"], naming_rows=naming_rows)
    version = await _sent(client, charity, worker, respelled, rows, phone=phone)
    assert (await _links(version), await _people(charity)) == ([*children, None], before)
    waiting = await AssessmentMember.objects.aget(assessment_id=version, position=2)
    assert (waiting.match_status, waiting.candidate_ids) == ("review", [children[0]])
    # The saver is told the same of every row.
    seen = await read(client, charity, worker, f"/assessments/{version}")
    assert all(_state(m) == _state(seen["members"][0]) for m in seen["members"])
    assert (seen["members"][0]["match_status"], seen["review_count"]) == (None, 0)


# What is typed over Sara's row and over Adam's → what becomes of either, and how many people it makes.
TYPED = {
    "spelling": ({"given_name": "Saraa"}, {"given_name": "Adamm"}, "kept", 0),
    "family name": ({"family_name": "Corrected"}, {"family_name": "Corrected"}, "kept", 0),
    "birth year": ({"birth_year": 2013}, {"birth_year": 2016}, "kept", 0),
    "newborn, the same name": ({"birth_year": 2026}, {"birth_year": 2026}, "waits", 0),
    "second name": ({"given_name": "Sara Joy"}, {"given_name": "Adam Joy"}, "kept", 0),
    "newborn": ({"given_name": "Zoe", "birth_year": 2026}, {"given_name": "Zoe", "birth_year": 2026}, "new", 1),
    "twin": ({"given_name": "Lucy"}, {"given_name": "Lucy"}, "new", 1),
    "one letter": ({"given_name": "Sari"}, {"given_name": "Adem"}, "waits", 0),
    "newborn, a like name": (
        {"given_name": "Saraa", "birth_year": 2026}, {"given_name": "Adamm", "birth_year": 2026}, "waits", 0,
    ),
    "Arabic": ({"given_name": "سارة", "family_name": "مثال"}, {"given_name": "آدم", "family_name": "مثال"}, "waits", 0),
    "Cyrillic": ({"given_name": "Сара"}, {"given_name": "Адам"}, "waits", 0),
}  # fmt: skip


@pytest.mark.parametrize("what", TYPED)
async def test_the_same_typed_over_the_childs_row_and_another_gets_one_answer(
    client, charity, first, children, worker, what
):
    *typed, outcome, made = TYPED[what]
    kept = {pk async for pk in Beneficiary.objects.filter(charity=charity).values_list("id", flat=True)}
    answers = []
    for position, change in enumerate(typed, start=1):
        rows = await _refilled(client, charity, worker, first["id"])
        rows[position] |= change
        version = await saved(client, charity, worker, next_version(first, first["round"]["id"], members=rows))
        link = (await _links(version["id"]))[position]
        assert (link == children[position - 1], link is None) == (outcome == "kept", outcome == "waits")
        assert await _people(charity) == len(kept) + made
        listed = await read(client, charity, worker, "/assessments", needs_review="true")
        answers.append(
            ([_state(m) for m in version["members"]].pop(position), version["review_count"], listed["count"])
        )
        await _undone(client, charity, worker, version["id"], kept)
    assert answers[0] == answers[1]
    waits = outcome == "waits"
    assert (answers[0][0]["match_status"], *answers[0][1:]) == (("review", 1, 1) if waits else (None, 0, 0))
    assert answers[0][0]["candidate_ids"] == answers[0][0]["candidates"] == []


# ── one answer about a hidden child, a sibling and someone who is gone ──

SARAH, ADAMS = {**SARA, "given_name": "Sarah"}, {**ADAM, "given_name": "Adams"}


async def _people_like_the_child(charity, children):
    """(who, their row, a row like it), with the register set so each time: the child with a file, her brother, either
    of them in another household, and the brother out of the register."""
    other = await sync_to_async(new_household)(charity, code="H-2026-0002", head="Uncle Example")
    sara, adam = (Beneficiary.objects.filter(id=pk) for pk in children)
    home = (await sara.aget()).household_id
    yield "child", SARA, SARAH
    yield "brother", ADAM, ADAMS
    await sara.aupdate(household=other)
    yield "child, moved", SARA, SARAH
    await sara.aupdate(household=home)
    await adam.aupdate(household=other)
    yield "brother, moved", ADAM, ADAMS
    await adam.adelete()
    yield "brother, left the register", ADAM, ADAMS


def _is(row: dict, person: dict) -> bool:
    return row["given_name"] == person["given_name"]


async def _written_twice(send, first, rows, person, near):
    return await send(rows + [person], based_on=first["id"])


async def _a_near_name_below(send, first, rows, person, near):
    return await send(rows + [near], based_on=first["id"])


async def _a_near_name_instead(send, first, rows, person, near):
    return await send([row for row in rows if not _is(row, person)] + [near], based_on=first["id"])


async def _taken_out_then_a_near_name(send, first, rows, person, near):
    without = await send([row for row in rows if not _is(row, person)], based_on=first["id"])
    return await send([near], based_on=without["id"])


async def _taken_out_then_back(send, first, rows, person, near):
    without = await send([row for row in rows if not _is(row, person)], based_on=first["id"])
    return await send([person], based_on=without["id"])


async def _a_near_name_on_a_fresh_visit(send, first, rows, person, near):
    return await send([near])


async def _a_fresh_visit(send, first, rows, person, near):
    return await send([person])


async def _a_phone_that_names_an_unknown_version(send, first, rows, person, near):
    return await send([person, near], based_on=str(uuid.uuid4()), phone=True)


async def _a_phone_that_names_a_deleted_version(send, first, rows, person, near):
    gone = await send(rows, based_on=first["id"])
    await HouseholdAssessment.objects.filter(id=gone["id"]).adelete()
    return await send([person, near], based_on=gone["id"], phone=True)


# What is typed → how the last row reads and how many rows wait.
SAID_OF_ALL = {
    _written_twice: ("review", 1),
    _a_near_name_below: ("review", 1),
    _a_near_name_instead: ("review", 1),
    _taken_out_then_a_near_name: ("review", 1),
    _taken_out_then_back: (None, 0),
    _a_near_name_on_a_fresh_visit: ("review", 1),
    _a_fresh_visit: (None, 0),
    _a_phone_that_names_an_unknown_version: ("review", 1),
    _a_phone_that_names_a_deleted_version: ("review", 1),
}


@pytest.mark.parametrize("typed", SAID_OF_ALL, ids=lambda typed: typed.__name__.strip("_"))
async def test_what_is_typed_about_a_child_with_a_file_is_answered_as_about_anybody(
    client, charity, first, children, worker, typed
):
    async def send(rows, based_on=None, phone=False) -> dict:
        body = form(first["round"]["id"], household_id=first["household"]["id"], members=rows)
        body |= {"based_on_id": based_on} if based_on else {}
        if not phone:
            return await saved(client, charity, worker, body)
        item = {**body, "client_uuid": str(uuid.uuid4())}
        sent = await client.post(
            url(charity, "/assessments/sync"), json={"items": [item]}, headers=auth_headers(worker)
        )
        [result] = sent.json()["results"]
        assert result["status"] == "created", result
        return await read(client, charity, worker, f"/assessments/{result['id']}")

    answers = {}
    async for who, person, near in _people_like_the_child(charity, children):
        kept = await _ids(charity)
        rows = await _refilled(client, charity, worker, first["id"])
        version = await typed(send, first, rows, person, near)
        listed = await read(client, charity, worker, "/assessments", needs_review="true")
        made = await _people(charity) - len(kept)
        answers[who] = ([_state(m) for m in version["members"]], version["review_count"], listed["count"], made)
        assert not set(children) & set(str(version).split("'"))
        await HouseholdAssessment.objects.exclude(id=first["id"]).adelete()
        await HouseholdAssessment.objects.filter(id=first["id"]).aupdate(is_latest=True)
        await Beneficiary.objects.filter(charity=charity).exclude(id__in=kept).adelete()
    assert len(answers) == 5 and all(answer == answers["child"] for answer in answers.values()), answers
    states, waiting, _listed, made = answers["child"]
    assert (states[-1]["match_status"], waiting, made) == (*SAID_OF_ALL[typed], 0)


@pytest.mark.parametrize("near_names", [False, True])
async def test_an_import_says_the_same_of_all_and_counts_the_rows_that_wait(
    client, charity, first, children, worker, near_names
):
    counts = {}
    async for who, person, near in _people_like_the_child(charity, children):
        written = near if near_names else person
        name = f"{written['given_name']} {written['family_name']}"
        content = sheet(
            [["A-1", "Mary Example", "+90 555 000 00 01", "North", "", "yes", "", name, str(written["birth_year"])]],
            HEADER[:9],
        )
        await HouseholdAssessment.objects.filter(id=first["id"]).aupdate(head_full_name="Mary Example")
        await BeneficiaryHousehold.objects.filter(id=first["household"]["id"]).aupdate(code="A-1")
        before = await _people(charity)
        for dry_run in (True, False):
            done = await commit(client, charity, worker, content, first["round"]["id"], dry_run=dry_run)
            counts.setdefault(who, []).append((done["summary"], await _people(charity) - before))
        await HouseholdAssessment.objects.exclude(id=first["id"]).adelete()
        await HouseholdAssessment.objects.filter(id=first["id"]).aupdate(is_latest=True)
    assert len(counts) == 5 and all(count == counts["child"] for count in counts.values()), counts
    for summary, made in counts["child"]:
        assert (summary["created"], summary["review"], made) == (1, int(near_names), 0)


async def test_whoever_is_told_the_links_decides_on_a_row_of_someone_who_is_gone(
    client, charity, household, first, children, worker, seer
):
    """The saver is told nothing and nobody is made; back in the household, the person is linked again."""
    other = await sync_to_async(new_household)(charity, code="H-2026-0002", head="Uncle Example")
    adam = Beneficiary.objects.filter(id=children[1])
    await adam.aupdate(household=other)
    before = await _people(charity)
    round_id = first["round"]["id"]
    rows = await _refilled(client, charity, worker, first["id"])
    version = await saved(client, charity, worker, next_version(first, round_id, members=rows))
    assert _state(version["members"][1]) == _state(version["members"][2]) and version["review_count"] == 0
    seen = await read(client, charity, seer, f"/assessments/{version['id']}")
    assert (seen["members"][2]["match_status"], seen["members"][2]["candidate_ids"]) == ("review", [])
    assert (seen["review_count"], await _people(charity)) == (1, before)
    await adam.aupdate(household=household)
    rows = await _refilled(client, charity, worker, version["id"])
    version = await saved(client, charity, worker, next_version(version, round_id, members=rows))
    assert (await _links(version["id"]))[1:] == children


# ── namesakes ──


async def _by_seer(client, charity, seer, household, *rosters) -> dict:
    """The rosters one after the other, each row linked to its person; the newest version."""
    r = await make_round(client, charity, seer)
    for rows in rosters:
        made = await saved(client, charity, seer, form(r["id"], household_id=household.id, members=rows))
    return made


async def _back_to(version: dict, kept: set) -> None:
    """The version as the newest again, without what came after it."""
    await HouseholdAssessment.objects.filter(version__gt=version["version"]).adelete()
    await HouseholdAssessment.objects.filter(id=version["id"]).aupdate(is_latest=True)
    await Beneficiary.objects.exclude(id__in=kept).adelete()


async def _typed(client, charity, worker, channel: str, before: dict, position: int, person: dict) -> tuple:
    """The person's row of the last version with what is typed now, by this way in: (the version's id, how many rows the
    worker is told wait)."""
    if channel == "import":
        await BeneficiaryHousehold.objects.filter(id=before["household"]["id"]).aupdate(code="A-1")
        name = f"{person['given_name']} {person['family_name']}"
        cells = ["A-1", "Mary Example", "+90 555 000 00 01", "North", "", "yes", "", name, str(person["birth_year"])]
        done = await commit(client, charity, worker, sheet([cells], HEADER[:9]), before["round"]["id"])
        assert done["summary"]["created"] == 1, done
        newest = await HouseholdAssessment.objects.aget(household_id=before["household"]["id"], is_latest=True)
        return str(newest.id), done["summary"]["review"]
    if channel == "form":
        rows = await _refilled(client, charity, worker, before["id"])
        rows[position]["birth_year"] = person["birth_year"]
        version = await _sent(client, charity, worker, before, [rows[position]], phone=False)
    else:
        item = form(before["round"]["id"], household_id=before["household"]["id"], members=[person])
        item["client_uuid"] = str(uuid.uuid4())
        sent = await client.post(
            url(charity, "/assessments/sync"), json={"items": [item]}, headers=auth_headers(worker)
        )
        [answer] = sent.json()["results"]
        version = answer["id"]
    return version, (await read(client, charity, worker, f"/assessments/{version}"))["review_count"]


UNDATED = [{**SARA, "birth_year": None}, {**ADAM, "birth_year": None}]


@pytest.mark.parametrize("channel", ["form", "phone", "import"])
@pytest.mark.parametrize("year_is_on", ["the register", "a later roster", "an earlier roster"])
async def test_a_newborn_namesake_waits_when_any_record_gives_the_year(
    client, charity, household, children, worker, seer, channel, year_is_on
):
    named = [{**row, "beneficiary_id": pk} for row, pk in zip(UNDATED, children, strict=True)]
    dated = [{**row, "beneficiary_id": pk} for row, pk in zip((SARA, ADAM), children, strict=True)]
    rosters = {"the register": [named], "a later roster": [named, dated], "an earlier roster": [dated, named]}
    if year_is_on != "the register":
        await Beneficiary.objects.filter(id__in=children).aupdate(date_of_birth=None)
    before = await _by_seer(client, charity, seer, household, *rosters[year_is_on])
    kept, answers = await _ids(charity), []
    for position, person in enumerate((SARA, ADAM)):
        version, waiting = await _typed(
            client, charity, worker, channel, before, position, {**person, "birth_year": 2026}
        )
        row = await AssessmentMember.objects.aget(assessment_id=version)
        assert (row.beneficiary_id, row.match_status, row.candidate_ids) == (None, "unclear", [children[position]])
        seen = await read(client, charity, worker, f"/assessments/{version}")
        answers.append((_state(seen["members"][0]), waiting, await _people(charity) - len(kept)))
        await _back_to(before, kept)
    assert answers[0] == answers[1] and answers[0][1:] == (1, 0)


@pytest.mark.parametrize("channel", ["form", "phone", "import"])
async def test_a_person_whose_year_nobody_wrote_keeps_their_record_when_it_is_added(
    client, charity, household, children, worker, seer, channel
):
    await Beneficiary.objects.filter(id__in=children).aupdate(date_of_birth=None)
    named = [{**row, "beneficiary_id": pk} for row, pk in zip(UNDATED, children, strict=True)]
    before = await _by_seer(client, charity, seer, household, named)
    kept = await _ids(charity)
    for position, person in enumerate((SARA, ADAM)):
        version, waiting = await _typed(client, charity, worker, channel, before, position, person)
        assert (await _links(version), waiting, await _people(charity)) == ([children[position]], 0, len(kept))
        await _back_to(before, kept)


@pytest.mark.parametrize("newborn_first", [True, False])
@pytest.mark.parametrize("channel", ["phone", "import"])
async def test_a_newborn_never_takes_the_place_of_the_grandparent_they_are_named_after(
    client, charity, household, children, worker, seer, channel, newborn_first
):
    await Beneficiary.objects.filter(id__in=children).aupdate(date_of_birth=date(1950, 1, 1))
    named = [{**row, "beneficiary_id": pk} for row, pk in zip(UNDATED, children, strict=True)]
    before = await _by_seer(client, charity, seer, household, named)
    await BeneficiaryHousehold.objects.filter(id=household.id).aupdate(code="A-1")
    kept, answers = await _ids(charity), []
    for position, person in enumerate((SARA, ADAM)):
        rows = [{**person, "birth_year": 2025}, {**person, "birth_year": 1950}]
        rows = rows if newborn_first else rows[::-1]
        if channel == "phone":
            body = form(before["round"]["id"], household_id=household.id, members=rows)
            version = await saved(client, charity, worker, body)
            waiting = version["review_count"]
        else:
            head = ["A-1", "Mary Example", "+90 555 000 00 01", "North", "", "yes", ""]
            cells = [[*head, f"{row['given_name']} {row['family_name']}", str(row["birth_year"])] for row in rows]
            done = await commit(client, charity, worker, sheet(cells, HEADER[:9]), before["round"]["id"])
            waiting = done["summary"]["review"]
            newest = await HouseholdAssessment.objects.aget(household_id=household.id, is_latest=True)
            version = await read(client, charity, worker, f"/assessments/{newest.id}")
        links = await _links(version["id"])
        assert links == ([None, children[position]] if newborn_first else [children[position], None])
        answers.append(([_state(m) for m in version["members"]], waiting, await _people(charity) - len(kept)))
        await _back_to(before, kept)
    assert answers[0] == answers[1] and answers[0][1:] == (1, 0)


# ── the id of the earlier row opens nothing ──


@pytest.mark.parametrize("phone", [False, True])
async def test_rows_whose_ids_are_swapped_keep_their_own_people(client, charity, respelled, children, worker, phone):
    before = await _people(charity)
    for names in (("Selma", "Omar"), ("Selmaa", "Omarr")):  # as they were written, then each with a slip
        newest = await HouseholdAssessment.objects.aget(household_id=respelled["household"]["id"], is_latest=True)
        rows = await _refilled(client, charity, worker, newest.id)
        ids = [row["previous_member_id"] for row in rows]
        rows[0] |= {"given_name": names[0], "previous_member_id": ids[1]}
        rows[1] |= {"given_name": names[1], "previous_member_id": ids[0]}
        version = await _sent(client, charity, worker, {**respelled, "id": str(newest.id)}, rows, phone=phone)
        assert (await _links(version), await _people(charity)) == ([*children, None], before)


async def test_two_rows_never_share_a_person(client, charity, first, children, worker):
    rows = await _refilled(client, charity, worker, first["id"])
    twice = [rows[0], {**rows[1], "family_name": "Again"}, rows[1], {**rows[2], "family_name": "Again"}, rows[2]]
    version = await saved(client, charity, worker, next_version(first, first["round"]["id"], members=twice))
    assert await _links(version["id"]) == [first["members"][0]["beneficiary_id"], None, children[0], None, children[1]]
    assert _state(version["members"][1]) == _state(version["members"][3])
    # Someone chosen by hand on one row is not taken by the row that was theirs.
    chosen = [{**ADAM, "previous_member_id": version["members"][4]["id"]}, {**ADAM, "beneficiary_id": children[1]}]
    version = await saved(client, charity, worker, next_version(version, first["round"]["id"], members=chosen))
    assert await _links(version["id"]) == [None, children[1]]


async def test_a_row_of_elsewhere_links_nothing(
    client, charity, other_charity, household, first, children, worker, seer, make_user
):
    """The row of another version, of another household and of another organization, and a row named without a version."""
    round_id = first["round"]["id"]
    second = await saved(client, charity, seer, next_version(first, round_id, members=[MARY]))
    neighbours = await saved(client, charity, seer, form(round_id, household={"head_name": "Peter Sample"}))
    await sync_to_async(modules_on)(other_charity)
    stranger = await sync_to_async(staff_with)(other_charity, make_user, "stranger@example.org", *ASSESSOR)
    abroad_round = await make_round(client, other_charity, stranger)
    abroad = await saved(client, other_charity, stranger, form(abroad_round["id"]))
    for based_on, row_id in (
        (second, first["members"][1]["id"]),
        (second, neighbours["members"][1]["id"]),
        (second, abroad["members"][1]["id"]),
        (None, second["members"][0]["id"]),
    ):
        row = {"given_name": "Selma", "family_name": "New", "birth_year": 2001, "previous_member_id": row_id}
        rows = [row]
        body = next_version(based_on, round_id, members=rows) if based_on else form(
            round_id, household_id=household.id, members=rows
        )  # fmt: skip
        version = await saved(client, charity, worker, body)
        person = await Beneficiary.objects.aget(id=(await _links(version["id"]))[0])
        assert (person.first_name, str(person.household_id)) == ("Selma", str(household.id))
        assert (version["members"][0]["match_status"], version["review_count"]) == (None, 0)
        await _undone(client, charity, worker, version["id"], {p for p in await _ids(charity) if p != person.id})
    # Nor is the version of another household or organization one to go on from.
    for foreign in (neighbours, abroad):
        refused = await save(client, charity, worker, {**body, "based_on_id": foreign["id"]})
        assert (refused.status_code, refused.json()["detail"]) == (409, "error.assessments.stale_version")


async def _ids(charity) -> set:
    return {pk async for pk in Beneficiary.objects.filter(charity=charity).values_list("id", flat=True)}


# ── a row that waits ──


async def test_an_unclear_row_waits_until_somebody_decides(client, charity, first, children, worker, seer):
    round_id, before = first["round"]["id"], await _people(charity)
    rows = await _refilled(client, charity, worker, first["id"])
    rows[1]["given_name"], rows[2]["given_name"] = "سارة", "آدم"
    version = first
    for _again in range(2):  # also in the version after
        version = await saved(client, charity, worker, next_version(version, round_id, members=rows))
        _mary, sister, brother = version["members"]
        assert _state(sister) == _state(brother) and sister["match_status"] == "review"
        assert (version["review_count"], await _people(charity)) == (2, before)
        for row, now in zip(rows, version["members"], strict=True):
            row["previous_member_id"] = now["id"]
    # Whoever sees the children is told whom each row may be.
    seen = await read(client, charity, seer, f"/assessments/{version['id']}")
    assert [m["candidate_ids"] for m in seen["members"][1:]] == [[children[0]], [children[1]]]
    assert (seen["members"][1]["match_status"], seen["review_count"]) == ("review", 2)

    path = url(charity, f"/assessments/{version['id']}/members/{sister['id']}/resolve")
    # Naming the child is answered like a stranger's id.
    answers = set()
    for person in (children[0], str(uuid.uuid4())):
        named = await client.post(path, json={"action": "link", "beneficiary_id": person}, headers=auth_headers(worker))
        answers.add((named.status_code, named.text))
    assert answers == {(400, f'{{"detail":"{NOT_HERE}"}}')}
    # A new person settles the row for the worker; it stays open for whoever sees the child it may be.
    made = await client.post(path, json={"action": "create"}, headers=auth_headers(worker))
    assert made.status_code == 200, made.text
    seen = await read(client, charity, worker, f"/assessments/{version['id']}")
    assert (seen["members"][1]["match_status"], seen["review_count"]) == (None, 1)
    seen = await read(client, charity, seer, f"/assessments/{version['id']}")
    assert (seen["members"][1]["candidate_ids"], seen["review_count"]) == ([children[0]], 2)

    # Written as the register has it, the other is found again.
    rows[2]["given_name"] = "Adam"
    version = await saved(client, charity, worker, next_version(version, round_id, members=rows))
    assert (await _links(version["id"]))[2] == children[1]


async def test_whoever_is_told_the_links_still_unlinks_a_row(client, charity, respelled, seer):
    """Leaving the person out is their decision: the row is matched by name."""
    rows = await _refilled(client, charity, seer, respelled["id"], naming_rows=False)
    version = await saved(client, charity, seer, next_version(respelled, respelled["round"]["id"], members=rows))
    assert [m["match_status"] for m in version["members"]] == ["created", "created", "review"]


# ── by what is written alone ──


@pytest.mark.parametrize(
    ("given", "family", "year", "expected"),
    [
        ("LINA", "example", 2015, Fit.SAME),
        ("Lina", "Example", 2017, Fit.SAME),
        ("Lina", "Example", 2018, Fit.UNCLEAR),
        ("Lina", "Example", None, Fit.SAME),
        ("Lina", "Other", 2016, Fit.SAME),
        ("Lina", "Other", 2019, Fit.UNCLEAR),
        ("Lina Joy", "Example", 2015, Fit.SAME),
        ("Lina Joy", "Example", 2026, Fit.UNCLEAR),
        ("Lena", "Example", 2015, Fit.UNCLEAR),
        ("Lena", "Example", 2026, Fit.OTHER),
        ("Zoe", "Example", 2015, Fit.OTHER),
        ("لينا", "مثال", 2015, Fit.UNCLEAR),
        ("Лина", "Example", 2026, Fit.UNCLEAR),
        ("—", "Example", 2015, Fit.UNCLEAR),
    ],
)
def test_whether_a_row_still_means_the_person(given, family, year, expected):
    row = {"given_name": given, "family_name": family, "birth_year": year}
    assert fit(row, "Lina", "Example", 2015) == expected
