"""Pydantic schemas for team endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from api.common_schemas import UpdateIn


class TeamMemberOut(BaseModel):
    id: UUID
    membership_id: UUID
    user_id: UUID
    user_name: str
    user_email: str
    role: str
    is_lead: bool
    joined_at: datetime


class TeamOut(BaseModel):
    id: UUID
    charity_id: UUID
    slug: str
    name: str
    description: str
    icon: str
    color: str
    is_system: bool
    sort_order: int
    members_count: int = 0
    members: list[TeamMemberOut] = []
    created_at: datetime
    updated_at: datetime


class TeamCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: str | None = None
    description: str = ""
    icon: str = ""
    color: str = "slate"
    sort_order: int = 0


class TeamUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "slug", "sort_order"})
    _null_to_empty_fields = frozenset({"description", "icon", "color"})

    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = None
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int | None = None


class TeamMemberAdd(BaseModel):
    membership_id: UUID
    role: str = ""
    is_lead: bool = False


class TeamMemberUpdate(UpdateIn):
    _non_null_fields = frozenset({"is_lead"})
    _null_to_empty_fields = frozenset({"role"})

    role: str | None = None
    is_lead: bool | None = None
