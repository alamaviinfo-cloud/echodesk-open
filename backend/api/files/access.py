"""Who sees which file in Files.

`files.view` opens the organization's folders and the files that belong to no other module. A file that belongs to a
record also needs the view permission of that record's module, wherever the file was moved:

- a file with a beneficiary, volunteer or task on it (`FIELD_PERMISSIONS`);
- a document sent with an application, which only the application names (`json_links`), by the application's kind.

Sensitive files also need `files.view_sensitive`, and a child's file follows the child shield (callers keep
`apps.orphans.shield.visible`). Owners hold every permission. Nothing hidden is named or counted: a direct id answers
404 like a missing one.

Seeing is not changing (`writable_files`): an application's document is renamed, moved, tagged or deleted from Files
only with the edit permission of its module.

Files itself is always on, so the files of a module that is switched off are closed here as if the permission were
missing. The per-viewer links (`/private-files/{token}`, `api.files.services.link_target`) ask again for the person,
the module, the sensitive flag and the child shield.
"""

import uuid
from dataclasses import dataclass
from functools import cache

from apps.modules.gate import module_enabled_sync

FILES_VIEW = "files.view"
# A file's own record fields: the permission that opens the record's module.
FIELD_PERMISSIONS = {
    "beneficiary_id": "beneficiaries.view",
    "volunteer_id": "volunteers.view",
    "task_id": "tasks.view",
}
# The switchable ones among them (tasks are always there).
RECORD_MODULES = ("beneficiaries", "volunteers")


@dataclass(frozen=True)
class JsonLink:
    """Applications of one kind name their documents in a JSON list of `{"file_id": …}`, with no foreign key to query:
    `view` opens the kind's module, `write` lets Files change the file. The ids are collected in Python, so every
    database gives the same answer; an organization's applications are few."""

    kind: str
    view: str
    write: str


@cache
def json_links() -> tuple[JsonLink, ...]:
    from api.applications.access import PERMISSION_PREFIX, permission

    return tuple(JsonLink(kind, permission(kind, "view"), permission(kind, "edit")) for kind in PERMISSION_PREFIX)


@dataclass(frozen=True)
class FileReader:
    """One person's view of one organization's files."""

    charity_id: object
    permissions: frozenset
    sensitive: bool
    # Kinds of applications whose module is off: their documents are closed here too.
    closed_kinds: frozenset = frozenset()

    @property
    def files_module(self) -> bool:
        return self.has(FILES_VIEW)

    def has(self, codename: str) -> bool:
        return codename in self.permissions


def reader_sync(user, charity) -> FileReader:
    from apps.rbac.services import RBACService

    # Owners get the whole catalog from get_user_permissions.
    permissions = frozenset(RBACService.get_user_permissions(user, charity)) if user is not None else frozenset()
    closed = closed_modules(charity.id)
    return FileReader(
        charity_id=charity.id,
        permissions=frozenset(p for p in permissions if p.partition(".")[0] not in closed),
        sensitive="files.view_sensitive" in permissions,
        closed_kinds=closed_kinds(charity.id),
    )


def closed_modules(charity_id) -> set[str]:
    """The modules that own records with files and are switched off: their screens are closed, and so are the files."""
    return {m for m in RECORD_MODULES if not module_enabled_sync(charity_id, m)}


def closed_kinds(charity_id) -> frozenset:
    if not module_enabled_sync(charity_id, "applications"):
        return frozenset(link.kind for link in json_links())
    closed = closed_modules(charity_id)
    return frozenset(link.kind for link in json_links() if link.view.partition(".")[0] in closed)


def module_open(f) -> bool:
    """Whether the module of the record this file belongs to is on (a link asks it again)."""
    closed = closed_modules(f.charity_id)
    if (f.beneficiary_id and "beneficiaries" in closed) or (f.volunteer_id and "volunteers" in closed):
        return False
    return f.id not in _application_file_ids(f.charity_id, list(closed_kinds(f.charity_id)))


def _file_ids_in(entries) -> list[uuid.UUID]:
    """The well-formed `file_id`s of a JSON list (anything else in it is skipped)."""
    found = []
    for entry in entries if isinstance(entries, list) else ():
        try:
            found.append(uuid.UUID(str(entry.get("file_id"))))
        except AttributeError, TypeError, ValueError:
            continue
    return found


def _application_file_ids(charity_id, kinds: list[str]) -> set:
    """File ids that applications of these kinds name."""
    from apps.applications.models import ApplicationSubmission

    if not kinds:
        return set()
    rows = ApplicationSubmission.objects.filter(charity_id=charity_id, kind__in=kinds)
    return {file_id for entries in rows.values_list("files", flat=True) for file_id in _file_ids_in(entries)}


def visible_files(reader: FileReader, qs):
    """`qs` (CharityFile rows of this organization) narrowed to what this person may see in Files."""
    if not reader.files_module:
        return qs.none()
    if not reader.sensitive:
        qs = qs.filter(is_sensitive=False)
    for field, permission in FIELD_PERMISSIONS.items():
        if not reader.has(permission):
            qs = qs.filter(**{f"{field}__isnull": True})
    refused = [link.kind for link in json_links() if link.kind in reader.closed_kinds or not reader.has(link.view)]
    if named := _application_file_ids(reader.charity_id, refused):
        qs = qs.exclude(id__in=named)
    return qs


def writable_files(reader: FileReader, qs):
    """`qs` (files this person sees) narrowed to the ones Files lets them change, move or delete. Reading an
    application's document is not enough to change it."""
    refused = [link.kind for link in json_links() if not reader.has(link.write)]
    if named := _application_file_ids(reader.charity_id, refused):
        qs = qs.exclude(id__in=named)
    return qs
