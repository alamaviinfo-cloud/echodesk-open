from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ActorOut(BaseModel):
    id: UUID
    name: str


class FieldChangeOut(BaseModel):
    field: str
    old: Any = None
    new: Any = None
    old_label: str | None = None
    new_label: str | None = None


class RootOut(BaseModel):
    model: str
    id: str
    repr: str


class ChangeEntryOut(BaseModel):
    id: UUID
    created_at: datetime
    actor: ActorOut | None
    source: str
    label: str
    request_id: UUID
    module: str
    model: str
    object_id: str
    object_repr: str
    action: str
    soft: bool
    changes: list[FieldChangeOut]
    hidden_fields: list[str]
    root: RootOut
    revertable: bool
    can_revert: bool
    reverted_at: datetime | None
    reverted_by: ActorOut | None
    revert_of: UUID | None


class ChangePageOut(BaseModel):
    results: list[ChangeEntryOut]
    has_more: bool


class RevertIn(BaseModel):
    # Undo even though the record was changed again since (those later changes are overwritten).
    force: bool = False


class RevertOut(BaseModel):
    reverted: int
    skipped: int = 0
    # Sensitive fields we never kept, so a restored record comes back without them.
    lost_fields: list[str] = []
