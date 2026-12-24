"""Schemas of the volunteer spreadsheet import (preview / commit)."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel

OnDuplicate = Literal["skip", "update_empty", "create_anyway"]
DefaultStatus = Literal["applied", "under_review", "approved", "active", "inactive"]
RowAction = Literal["create", "update", "restore", "skip", "error"]
RowResult = Literal["created", "updated", "restored", "unchanged", "skipped", "failed"]


class ImportIssue(BaseModel):
    field: str
    code: str


class ImportColumn(BaseModel):
    index: int
    header: str
    field: str | None
    # The auto-mapper picked this field (the UI marks it "otomatik").
    auto: bool
    samples: list[str]
    # Sample values withheld (sensitive column, viewer lacks volunteers.view_sensitive).
    samples_hidden: bool


class ImportFieldInfo(BaseModel):
    key: str
    required: bool
    sensitive: bool
    multiple: bool


class DuplicateVolunteer(BaseModel):
    id: UUID
    code: str
    name: str


class ImportDuplicate(BaseModel):
    source: Literal["existing", "file"]
    # email | phone | national_id ("sensitive" for viewers who may not see national IDs)
    by: list[str]
    volunteer: DuplicateVolunteer | None = None
    row: int | None = None


class ImportPreviewRow(BaseModel):
    row: int
    values: dict[str, Any]
    hidden: list[str]
    errors: list[ImportIssue]
    warnings: list[ImportIssue]
    duplicate: ImportDuplicate | None = None
    restores: bool
    actions: dict[OnDuplicate, RowAction]


class ImportSummary(BaseModel):
    total: int
    valid: int
    errors: int
    warnings: int
    duplicates_existing: int
    duplicates_in_file: int
    restores: int


class ImportPreviewOut(BaseModel):
    file_name: str
    columns: list[ImportColumn]
    fields: list[ImportFieldInfo]
    missing_required: list[str]
    rows: list[ImportPreviewRow]
    summary: ImportSummary
    can_update: bool
    default_statuses: list[str]


class ImportOptions(BaseModel):
    on_duplicate: OnDuplicate = "skip"
    default_status: DefaultStatus = "applied"
    dry_run: bool = False


class ImportCommitRow(BaseModel):
    row: int
    result: RowResult
    volunteer_id: UUID | None
    name: str
    errors: list[ImportIssue]


class ImportCommitOut(BaseModel):
    total: int
    created: int
    updated: int
    restored: int
    unchanged: int
    skipped: int
    failed: int
    dry_run: bool
    # The change-history request of the import: undo it as one step (null for dry runs / no writes).
    request_id: UUID | None
    rows: list[ImportCommitRow]
