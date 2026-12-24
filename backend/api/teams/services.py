"""Service layer for team endpoints."""

from uuid import UUID

from asgiref.sync import sync_to_async
from django.db.models import Count
from django.utils.text import slugify
from fastapi import HTTPException

from apps.teams.models import Team, TeamMembership
from apps.tenants.models import Membership


def _list_teams_sync(charity_id: UUID, search: str | None):
    qs = Team.objects.filter(charity_id=charity_id).annotate(members_count=Count("team_memberships"))
    if search:
        qs = qs.filter(name__icontains=search)
    return list(qs)


async def list_teams(charity_id: UUID, *, search: str | None = None):
    return await sync_to_async(_list_teams_sync)(charity_id, search)


def _load_team_with_members_sync(team_id: UUID):
    team = Team.objects.annotate(members_count=Count("team_memberships")).filter(id=team_id).first()
    if not team:
        return None
    memberships = list(
        team.team_memberships.select_related("membership", "membership__user").order_by("-is_lead", "joined_at")
    )
    return team, memberships


async def load_team(team_id: UUID):
    return await sync_to_async(_load_team_with_members_sync)(team_id)


async def get_team(charity, team_id: UUID) -> Team:
    team = await Team.objects.filter(id=team_id, charity=charity).afirst()
    if not team:
        raise HTTPException(status_code=404, detail="error.team.not_found")
    return team


def _generate_unique_slug_sync(charity_id: UUID, base: str) -> str:
    slug = slugify(base, allow_unicode=False)
    if not slug:
        slug = "team"
    candidate = slug
    counter = 2
    while Team.objects.filter(charity_id=charity_id, slug=candidate).exists():
        candidate = f"{slug}-{counter}"
        counter += 1
    return candidate


async def create_team(charity, data: dict) -> Team:
    slug = data.pop("slug", None)
    if slug:
        slug = slugify(slug, allow_unicode=False)
        if await Team.objects.filter(charity=charity, slug=slug).aexists():
            raise HTTPException(status_code=400, detail="error.team.slug_exists")
    else:
        slug = await sync_to_async(_generate_unique_slug_sync)(charity.id, data["name"])
    return await Team.objects.acreate(charity=charity, slug=slug, **data)


async def update_team(team: Team, data: dict) -> Team:
    if team.is_system and ("name" in data or "slug" in data):
        # Allow name change but not slug change on system teams.
        data.pop("slug", None)

    if "slug" in data and data["slug"] is not None:
        new_slug = slugify(data["slug"], allow_unicode=False)
        if new_slug != team.slug:
            if await Team.objects.filter(charity_id=team.charity_id, slug=new_slug).exclude(id=team.id).aexists():
                raise HTTPException(status_code=400, detail="error.team.slug_exists")
            data["slug"] = new_slug

    for field, value in data.items():
        setattr(team, field, value)
    await team.asave()
    return team


async def delete_team(team: Team):
    if team.is_system:
        raise HTTPException(status_code=400, detail="error.team.cannot_delete_system")
    await team.adelete()


async def add_member(team: Team, charity, data: dict) -> TeamMembership:
    membership_id = data.pop("membership_id")
    membership = await Membership.objects.filter(id=membership_id, charity=charity).afirst()
    if not membership:
        raise HTTPException(status_code=404, detail="error.membership.not_found")
    if await TeamMembership.objects.filter(team=team, membership=membership).aexists():
        raise HTTPException(status_code=400, detail="error.team.member_exists")
    return await TeamMembership.objects.acreate(team=team, membership=membership, **data)


async def remove_member(tm: TeamMembership) -> None:
    await tm.adelete()


async def update_member(tm: TeamMembership, data: dict) -> TeamMembership:
    for field, value in data.items():
        setattr(tm, field, value)
    await tm.asave()
    return tm


def _list_member_teams_sync(membership_id: UUID):
    return list(
        TeamMembership.objects.filter(membership_id=membership_id)
        .select_related("team")
        .order_by("team__sort_order", "team__name")
    )


async def list_member_teams(membership_id: UUID):
    return await sync_to_async(_list_member_teams_sync)(membership_id)
