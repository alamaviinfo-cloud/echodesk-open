"""FastAPI routes for team management."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.concurrency import ensure_unchanged, if_match_header
from api.dependencies import get_charity_from_path, get_current_user, require_permission
from apps.teams.models import Team, TeamMembership

from . import services
from .schemas import (
    TeamCreate,
    TeamMemberAdd,
    TeamMemberOut,
    TeamMemberUpdate,
    TeamOut,
    TeamUpdate,
)

router = APIRouter(prefix="/charities/{charity_id}/teams", tags=["teams"])


def _member_out(tm: TeamMembership) -> TeamMemberOut:
    return TeamMemberOut(
        id=tm.id,
        membership_id=tm.membership_id,
        user_id=tm.membership.user_id,
        user_name=tm.membership.user.full_name,
        user_email=tm.membership.user.email,
        role=tm.role,
        is_lead=tm.is_lead,
        joined_at=tm.joined_at,
    )


def _team_out(team, members) -> TeamOut:
    return TeamOut(
        id=team.id,
        charity_id=team.charity_id,
        slug=team.slug,
        name=team.name,
        description=team.description,
        icon=team.icon,
        color=team.color,
        is_system=team.is_system,
        sort_order=team.sort_order,
        members_count=getattr(team, "members_count", len(members)),
        members=[_member_out(tm) for tm in members],
        created_at=team.created_at,
        updated_at=team.updated_at,
    )


async def _build_team_response(team_id: UUID) -> TeamOut:
    loaded = await services.load_team(team_id)
    if not loaded:
        raise HTTPException(status_code=404, detail="error.team.not_found")
    return _team_out(*loaded)


# ── Team CRUD ──


@router.get(
    "",
    response_model=list[TeamOut],
    dependencies=[Depends(require_permission("teams.view", "members.view"))],
)
async def list_teams(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    search: str | None = Query(None),
):
    teams = await services.list_teams(charity.id, search=search)
    return [_team_out(t, []) for t in teams]


@router.post(
    "",
    response_model=TeamOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("teams.create"))],
)
async def create_team(
    data: TeamCreate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    team = await services.create_team(charity, data.model_dump())
    return await _build_team_response(team.id)


@router.get(
    "/{team_id}",
    response_model=TeamOut,
    dependencies=[Depends(require_permission("teams.view", "members.view"))],
)
async def get_team(
    team_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    await services.get_team(charity, team_id)
    return await _build_team_response(team_id)


@router.patch(
    "/{team_id}",
    response_model=TeamOut,
    dependencies=[Depends(require_permission("teams.edit"))],
)
async def update_team(
    team_id: UUID,
    data: TeamUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    if_match: str | None = Depends(if_match_header),
):
    team = await services.get_team(charity, team_id)
    await ensure_unchanged(Team, team_id, charity.id, if_match)
    await services.update_team(team, data.model_dump(exclude_unset=True))
    return await _build_team_response(team.id)


@router.delete(
    "/{team_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("teams.delete"))],
)
async def delete_team(
    team_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    team = await services.get_team(charity, team_id)
    await services.delete_team(team)


# ── Member assignment ──


@router.post(
    "/{team_id}/members",
    response_model=TeamOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("teams.assign_members"))],
)
async def add_team_member(
    team_id: UUID,
    data: TeamMemberAdd,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    team = await services.get_team(charity, team_id)
    await services.add_member(team, charity, data.model_dump())
    return await _build_team_response(team.id)


@router.patch(
    "/{team_id}/members/{member_id}",
    response_model=TeamOut,
    dependencies=[Depends(require_permission("teams.assign_members"))],
)
async def update_team_member(
    team_id: UUID,
    member_id: UUID,
    data: TeamMemberUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    team = await services.get_team(charity, team_id)
    tm = await TeamMembership.objects.filter(id=member_id, team=team).select_related("membership").afirst()
    if not tm:
        raise HTTPException(status_code=404, detail="error.team.member_not_found")
    await services.update_member(tm, data.model_dump(exclude_unset=True))
    return await _build_team_response(team.id)


@router.delete(
    "/{team_id}/members/{member_id}",
    response_model=TeamOut,
    dependencies=[Depends(require_permission("teams.assign_members"))],
)
async def remove_team_member(
    team_id: UUID,
    member_id: UUID,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    team = await services.get_team(charity, team_id)
    tm = await TeamMembership.objects.filter(id=member_id, team=team).afirst()
    if not tm:
        raise HTTPException(status_code=404, detail="error.team.member_not_found")
    await services.remove_member(tm)
    return await _build_team_response(team.id)
