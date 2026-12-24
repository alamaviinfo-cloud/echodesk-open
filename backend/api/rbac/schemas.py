from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from api.common_schemas import UpdateIn
from apps.rbac.grants import MAX_CUSTOM_LEVEL


class PermissionOut(BaseModel):
    id: UUID
    codename: str
    name: str
    category_name: str


class RoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = ""
    hierarchy_level: int = Field(default=0, ge=0, le=MAX_CUSTOM_LEVEL)
    permission_codenames: list[str] = []


class RoleUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "hierarchy_level", "permission_codenames"})
    _null_to_empty_fields = frozenset({"description"})

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    hierarchy_level: int | None = Field(default=None, ge=0, le=MAX_CUSTOM_LEVEL)
    permission_codenames: list[str] | None = None


class RoleOut(BaseModel):
    id: UUID
    name: str
    description: str
    is_system: bool
    is_default: bool
    hierarchy_level: int
    permissions: list[str]
    # Members currently holding the role (shown on role cards and in the editor).
    member_count: int = 0

    @classmethod
    def from_role(cls, role, *, member_count: int = 0) -> "RoleOut":
        return cls(
            id=role.id,
            name=role.name,
            description=role.description,
            is_system=role.is_system,
            is_default=role.is_default,
            hierarchy_level=role.hierarchy_level,
            permissions=sorted(p.codename for p in role.permissions.all()),
            member_count=member_count,
        )


class RoleAssignRequest(BaseModel):
    membership_id: UUID
    role_id: UUID


class UserPermissionsOut(BaseModel):
    user_id: UUID
    charity_id: UUID
    roles: list[str]
    permissions: list[str]
    # The caller's own membership ("my row" on boards, my steps).
    membership_id: UUID | None = None
    # `Membership.is_owner`, not the role name.
    is_owner: bool = False


class SuggestedRoleOut(BaseModel):
    key: str
    module: str
    name: str
    description: str
    hierarchy_level: int
    permissions: list[str]
    # The organization's role already carrying this name (created earlier or its own), else None; `role_permissions`
    # are that role's own (they may have been edited), `matches` whether they are still exactly the suggestion's.
    role_id: UUID | None = None
    role_permissions: list[str] = []
    matches: bool = False


class AuditEntryOut(BaseModel):
    id: UUID
    action: str
    created_at: datetime
    actor_id: UUID | None = None
    actor_name: str = ""
    target_user_id: UUID | None = None
    target_name: str = ""
    role_id: UUID | None = None
    role_name: str = ""
    # The permission codenames a role change added or took away.
    permissions: list[str] = []
