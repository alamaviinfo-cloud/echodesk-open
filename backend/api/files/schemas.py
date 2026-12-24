from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class FolderOut(BaseModel):
    id: UUID
    name: str
    parent_id: UUID | None = None
    sort_order: int
    children: list["FolderOut"] | None = None


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    parent_id: UUID | None = None


class FolderUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class FileOut(BaseModel):
    id: UUID
    name: str
    folder_id: UUID | None = None
    folder_name: str = ""
    consent_missing: bool = False
    # A signed, short-lived link for this viewer.
    download_url: str = ""
    mime_type: str
    size: int | None
    tags: list[str]
    note: str = ""
    expires_at: date | None
    is_sensitive: bool
    task_id: UUID | None
    volunteer_id: UUID | None
    beneficiary_id: UUID | None
    uploaded_by_name: str = ""
    created_at: datetime


class FileListOut(BaseModel):
    count: int
    results: list[FileOut]


class FileUpdate(BaseModel):
    name: str | None = None
    tags: list[str] | None = None
    note: str | None = None
    expires_at: date | None = None
    is_sensitive: bool | None = None
    folder_id: UUID | None = None
    task_id: UUID | None = None
    volunteer_id: UUID | None = None
    beneficiary_id: UUID | None = None


class FileBulkIn(BaseModel):
    """One action over many files (the file list's multi-select)."""

    ids: list[UUID] = Field(min_length=1, max_length=500)
    action: Literal["delete", "move", "tag"]
    folder_id: UUID | None = None
    tags: list[str] | None = None


class FileBulkOut(BaseModel):
    succeeded: list[UUID]
    failed: list[UUID]
