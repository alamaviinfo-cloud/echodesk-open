"""Teams: the default ones, who may change them, and their members."""

import pytest
from asgiref.sync import sync_to_async

from apps.teams.models import Team, TeamMembership
from apps.teams.services import DEFAULT_TEAMS, seed_default_teams
from tests.conftest import auth_headers
from tests.people import member_with
from tests.task_helpers import membership_of, url

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def system_team(charity):
    seed_default_teams(charity)
    return Team.objects.get(charity=charity, slug="operations")


def test_the_default_teams_are_made_once(charity):
    Team.objects.filter(charity=charity).delete()
    assert seed_default_teams(charity) == len(DEFAULT_TEAMS)
    assert seed_default_teams(charity) == 0
    assert Team.objects.filter(charity=charity, is_system=True).count() == len(DEFAULT_TEAMS)
    # No team for work this release has no module for.
    assert not Team.objects.filter(charity=charity, slug__in=("finance", "fundraising")).exists()


async def test_a_team_is_made_renamed_and_deleted_a_system_team_stays(client, charity, owner_user, system_team):
    headers = auth_headers(owner_user)
    made = await client.post(url(charity, "/teams"), json={"name": "Press Office"}, headers=headers)
    assert made.status_code == 201 and (made.json()["slug"], made.json()["is_system"]) == ("press-office", False)
    taken = await client.post(url(charity, "/teams"), json={"name": "Field", "slug": "operations"}, headers=headers)
    assert (taken.status_code, taken.json()["detail"]) == (400, "error.team.slug_exists")

    path = url(charity, f"/teams/{system_team.id}")
    renamed = await client.patch(path, json={"name": "Field", "slug": "field"}, headers=headers)
    assert (renamed.json()["name"], renamed.json()["slug"]) == ("Field", "operations")
    kept = await client.delete(path, headers=headers)
    assert (kept.status_code, kept.json()["detail"]) == (400, "error.team.cannot_delete_system")
    gone = await client.delete(url(charity, f"/teams/{made.json()['id']}"), headers=headers)
    assert gone.status_code == 204


async def test_members_join_once_and_leave(client, charity, other_charity, owner_user, member_membership, system_team):
    headers, path = auth_headers(owner_user), url(charity, f"/teams/{system_team.id}/members")
    body = {"membership_id": str(member_membership.id), "is_lead": True}
    joined = await client.post(path, json=body, headers=headers)
    assert joined.status_code == 201 and joined.json()["members"][0]["is_lead"] is True
    again = await client.post(path, json=body, headers=headers)
    assert (again.status_code, again.json()["detail"]) == (400, "error.team.member_exists")

    foreign = await sync_to_async(lambda: membership_of(other_charity.created_by, other_charity))()
    refused = await client.post(path, json={"membership_id": str(foreign.id)}, headers=headers)
    assert refused.status_code == 404

    listed = (await client.get(url(charity, "/members"), headers=headers)).json()
    row = next(m for m in listed if m["id"] == str(member_membership.id))
    assert [t["slug"] for t in row["teams"]] == ["operations"]
    left = await client.delete(f"{path}/{joined.json()['members'][0]['id']}", headers=headers)
    assert left.json()["members_count"] == 0 and not await TeamMembership.objects.aexists()


async def test_each_change_asks_for_its_own_permission(
    client, charity, make_user, outsider_user, member_membership, system_team
):
    viewer = await sync_to_async(member_with)(charity, make_user, "viewer@example.org", "teams.view")
    nobody = await sync_to_async(member_with)(charity, make_user, "nobody@example.org", "files.view")
    one = f"/teams/{system_team.id}"
    assert (await client.get(url(charity, "/teams"))).status_code == 401
    for path in ("/teams", one):
        assert (await client.get(url(charity, path), headers=auth_headers(viewer))).status_code == 200
        for user in (nobody, outsider_user):
            assert (await client.get(url(charity, path), headers=auth_headers(user))).status_code == 403
    writes = (
        ("teams.create", "POST", "/teams", {"name": "New"}, 201),
        ("teams.edit", "PATCH", one, {"name": "New"}, 200),
        ("teams.assign_members", "POST", f"{one}/members", {"membership_id": str(member_membership.id)}, 201),
        ("teams.delete", "DELETE", one, None, 400),  # let through, and refused because it is a system team
    )
    for codename, method, path, body, status in writes:
        holder = await sync_to_async(member_with)(charity, make_user, f"{codename}@example.org", codename)
        rest = [c for c, *_ in writes if c != codename]
        without = await sync_to_async(member_with)(charity, make_user, f"no-{codename}@example.org", *rest)
        for user, expected in ((viewer, 403), (without, 403), (holder, status)):
            response = await client.request(method, url(charity, path), json=body, headers=auth_headers(user))
            assert response.status_code == expected, (codename, user.email, response.text)
