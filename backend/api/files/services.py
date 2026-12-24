"""Service layer of the organization's files: folders, uploads, edits and per-viewer links."""

from datetime import timedelta

from asgiref.sync import sync_to_async
from django.core.files.base import ContentFile
from django.utils import timezone
from fastapi import HTTPException

from apps.files.models import DEFAULT_CHARITY_FOLDERS, CharityFile, FileFolder
from apps.orphans import shield
from apps.orphans.shield import visible
from apps.uploads import links

from . import access as file_access

_FILE_RELATED = ("uploaded_by", "folder", "beneficiary")
PERMISSION_DENIED = "error.auth.permission_denied"
FOLDER_NOT_FOUND = "error.files.folder_not_found"
FOLDER_EXISTS = "error.files.folder_exists"

CONTEXT_FIELDS = ("task_id", "volunteer_id", "beneficiary_id")


# ── Folders ──


def ensure_default_folders_sync(charity_id) -> None:
    """The first folders, only while the organization has none: a deleted one does not come back on the next view."""
    if FileFolder.objects.filter(charity_id=charity_id).exists():
        return
    # `ignore_conflicts`: two first visits at once must not fail on the unique names.
    FileFolder.objects.bulk_create(
        [FileFolder(charity_id=charity_id, name=name, sort_order=i) for i, name in enumerate(DEFAULT_CHARITY_FOLDERS)],
        ignore_conflicts=True,
    )


def serialize_folder(f: FileFolder, children: list | None = None) -> dict:
    data = {"id": f.id, "name": f.name, "parent_id": f.parent_id, "sort_order": f.sort_order}
    if children is not None:
        data["children"] = children
    return data


def _folder_tree_sync(charity) -> list[dict]:
    """All folders in one query, nested in memory."""
    ensure_default_folders_sync(charity.id)
    by_parent: dict = {}
    for f in FileFolder.objects.filter(charity=charity):
        by_parent.setdefault(f.parent_id, []).append(f)

    def build(parent_id):
        return [serialize_folder(f, children=build(f.id)) for f in by_parent.get(parent_id, [])]

    return build(None)


async def folder_tree(charity):
    return await sync_to_async(_folder_tree_sync)(charity)


def _visible_folder(reader, folder_id) -> FileFolder:
    """A folder of this organization, for someone who may open Files; the 404 of a missing one otherwise."""
    folder = FileFolder.objects.filter(id=folder_id, charity_id=reader.charity_id).first()
    if folder is None or not reader.files_module:
        raise HTTPException(status_code=404, detail=FOLDER_NOT_FOUND)
    return folder


def _ensure_name_free(charity_id, parent_id, name: str, *, exclude_id=None) -> None:
    taken = FileFolder.objects.filter(charity_id=charity_id, parent_id=parent_id, name=name)
    if taken.exclude(id=exclude_id).exists():
        raise HTTPException(status_code=400, detail=FOLDER_EXISTS)


def _create_folder_sync(charity, data: dict, reader) -> dict:
    parent = _visible_folder(reader, data["parent_id"]) if data.get("parent_id") else None
    _ensure_name_free(charity.id, parent.id if parent else None, data["name"])
    return serialize_folder(FileFolder.objects.create(charity=charity, parent=parent, name=data["name"]))


async def create_folder(charity, data, reader):
    return await sync_to_async(_create_folder_sync)(charity, data, reader)


def _rename_folder_sync(charity, folder_id, name: str, reader) -> dict:
    f = _visible_folder(reader, folder_id)
    if name != f.name:
        _ensure_name_free(charity.id, f.parent_id, name, exclude_id=f.id)
        f.name = name
        f.save(update_fields=["name"])
    return serialize_folder(f)


async def rename_folder(charity, folder_id, name: str, reader):
    return await sync_to_async(_rename_folder_sync)(charity, folder_id, name, reader)


def _subtree_ids(folder: FileFolder) -> list:
    ids, frontier = [folder.id], [folder.id]
    while frontier:
        frontier = list(FileFolder.objects.filter(parent_id__in=frontier).values_list("id", flat=True))
        ids.extend(frontier)
    return ids


def _delete_folder_sync(folder_id, reader) -> None:
    f = _visible_folder(reader, folder_id)
    # The folder goes with its subfolders, and all their files move up to its parent. A file this person may not see
    # (a child's, another module's) or may not change keeps the folder in place: nobody moves a file they may not move.
    files = CharityFile.objects.filter(folder_id__in=_subtree_ids(f))
    live = files.filter(is_deleted=False)
    seen = file_access.visible_files(reader, visible(live, prefix="beneficiary__"))
    if live.exclude(id__in=file_access.writable_files(reader, seen).values("id")).exists():
        raise HTTPException(status_code=400, detail="error.files.system_folder")
    files.update(folder=f.parent)
    f.delete()  # children cascade


async def delete_folder(folder_id, reader) -> None:
    await sync_to_async(_delete_folder_sync)(folder_id, reader)


# ── Links to the bytes ──
#
# Bytes are never exposed through a public /media URL. Each serialized file carries a per-viewer link
# (`apps.uploads.links`): it names the file and the person of the request, ends with the next 15-minute window, and
# `/private-files/{token}` checks that person's access again at every request. Outside a request there is no viewer and
# so no link.


def file_download_url(f: CharityFile) -> str:
    return links.mint("file", f.id) if f.file else ""


def link_target(file_id, user):
    """`apps.uploads.links` resolver: the bytes of a file the user may open now."""
    f = CharityFile.objects.filter(id=file_id, is_deleted=False).exclude(file="").select_related("charity").first()
    if f is None or not may_see_file(f, user):
        return None
    return links.Target(field=f.file, name=f.name, mime=f.mime_type or "application/octet-stream")


def may_see_file(f: CharityFile, user) -> bool:
    """The part of the rule that a link asks again: still an active member of an active organization, a sensitive file
    only with `files.view_sensitive`, a child's file only for whoever may see the child, and the module of the record
    it belongs to is on. That module's own permission was asked by the screen that made the link."""
    from apps.rbac.services import RBACService
    from apps.tenants.models import Membership

    member = Membership.objects.filter(user=user, charity_id=f.charity_id, status=Membership.Status.ACTIVE)
    if not f.charity.is_active or not member.exists() or not file_access.module_open(f):
        return False
    if f.is_sensitive and not (
        RBACService.is_owner(user, f.charity) or RBACService.has_permission(user, f.charity, "files.view_sensitive")
    ):
        return False
    if (
        f.beneficiary_id
        and shield.child_has_file(f.beneficiary_id)
        and not shield.link_sees_orphan_children(user, f.charity)
    ):
        return False
    return True


# ── Files ──


def serialize_file(f: CharityFile) -> dict:
    return {
        "id": f.id,
        "name": f.name,
        "folder_id": f.folder_id,
        "folder_name": f.folder.name if f.folder else "",
        "consent_missing": bool(f.beneficiary and not f.beneficiary.consent_photo_at),
        "download_url": file_download_url(f),
        "mime_type": f.mime_type,
        "size": f.size,
        "tags": f.tags or [],
        "note": f.note,
        "expires_at": f.expires_at,
        "is_sensitive": f.is_sensitive,
        "task_id": f.task_id,
        "volunteer_id": f.volunteer_id,
        "beneficiary_id": f.beneficiary_id,
        "uploaded_by_name": f.uploaded_by.full_name if f.uploaded_by else "",
        "created_at": f.created_at,
    }


def _validate_context(charity, data: dict):
    """Every referenced record must belong to this organization."""
    from apps.beneficiaries.models import Beneficiary
    from apps.tasks.models import Task
    from apps.volunteers.models import Volunteer

    # A child with a child file is a missing record here for whoever may not see it (apps/orphans/shield.py).
    records = {
        "task_id": Task.objects.filter(charity=charity),
        "volunteer_id": Volunteer.objects.filter(charity=charity),
        "beneficiary_id": visible(Beneficiary.objects.filter(charity=charity)),
    }
    for field, rows in records.items():
        if data.get(field) and not rows.filter(id=data[field]).exists():
            raise HTTPException(status_code=404, detail=_not_found_code(field))


def _not_found_code(field: str) -> str:
    return f"error.files.{field.removesuffix('_id')}_not_found"


def visible_files_sync(reader):
    """The organization's live files this person may see in Files (`api/files/access.py`); a child's file stays out
    like the child (apps/orphans/shield.py)."""
    qs = visible(CharityFile.objects.filter(charity_id=reader.charity_id, is_deleted=False), prefix="beneficiary__")
    return file_access.visible_files(reader, qs)


def _list_files_sync(reader, filters) -> dict:
    qs = visible_files_sync(reader).select_related(*_FILE_RELATED)
    for field in (*CONTEXT_FIELDS, "folder_id"):
        if filters.get(field):
            qs = qs.filter(**{field: filters[field]})
    if filters.get("tag"):
        # Not `__contains`: SQLite has no JSON containment.
        tagged = [pk for pk, tags in qs.values_list("id", "tags") if filters["tag"] in (tags or [])]
        qs = qs.filter(id__in=tagged)
    if filters.get("q"):
        qs = qs.filter(name__icontains=filters["q"])
    if filters.get("expiring"):
        horizon = timezone.localdate() + timedelta(days=30)
        qs = qs.filter(expires_at__isnull=False, expires_at__lte=horizon)
    count = qs.count()
    offset, limit = filters["offset"], filters["limit"]
    return {"count": count, "results": [serialize_file(f) for f in qs[offset : offset + limit]]}


async def list_files(reader, filters):
    return await sync_to_async(_list_files_sync)(reader, filters)


def _ensure_may_place(reader, charity, meta: dict) -> None:
    """An upload or edit puts a file only where its person may see it: a folder of this organization, a record of a
    module they read. The answer is the same 404 as for a missing one (no probing by id)."""
    if meta.get("folder_id"):
        _visible_folder(reader, meta["folder_id"])
    for field, permission in file_access.FIELD_PERMISSIONS.items():
        if meta.get(field) and not reader.has(permission):
            raise HTTPException(status_code=404, detail=_not_found_code(field))
    _validate_context(charity, meta)


def _store(charity, user, upload: dict, meta: dict) -> CharityFile:
    f = CharityFile(
        charity=charity,
        name=meta.get("name") or upload["filename"],
        mime_type=upload["content_type"] or "",
        size=len(upload["content"]),
        tags=meta.get("tags") or [],
        note=meta.get("note") or "",
        expires_at=meta.get("expires_at"),
        is_sensitive=meta.get("is_sensitive", False),
        folder_id=meta.get("folder_id"),
        uploaded_by=user,
        **{field: meta.get(field) for field in CONTEXT_FIELDS},
    )
    f.file.save(upload["filename"], ContentFile(upload["content"]), save=True)
    return f


def store_module_file(charity, user, upload: dict, meta: dict) -> CharityFile:
    """A module's own file (an application's document), outside any folder. The module has checked the ids in `meta`."""
    return _store(charity, user, upload, meta)


def _create_file_sync(charity, user, upload: dict, meta: dict) -> dict:
    """A file stored by a module's own screen, whose gate already decided who may add it."""
    _validate_context(charity, meta)
    return _serialized(_store(charity, user, upload, meta).id)


def _serialized(file_id) -> dict:
    return serialize_file(CharityFile.objects.select_related(*_FILE_RELATED).get(id=file_id))


def _upload_file_sync(charity, user, upload: dict, meta: dict, reader) -> dict:
    _ensure_may_place(reader, charity, meta)
    return _serialized(_store(charity, user, upload, meta).id)


async def upload_file(charity, user, upload, meta, reader):
    return await sync_to_async(_upload_file_sync)(charity, user, upload, meta, reader)


def _save_edited(f: CharityFile, data: dict) -> None:
    """Only the changed fields, so a stale row never writes old values over somebody else's edit."""
    for name, value in data.items():
        setattr(f, name, value)
    names = {CharityFile._meta.get_field(name).name for name in data}
    f.save(update_fields=sorted(names | {"updated_at"}))


def _update_file_sync(charity, file_id, data: dict, reader):
    f = visible_files_sync(reader).filter(id=file_id).first()
    if not f:
        return None
    if not file_access.writable_files(reader, CharityFile.objects.filter(id=f.id)).exists():
        raise HTTPException(status_code=403, detail=PERMISSION_DENIED)
    _ensure_may_place(reader, charity, data)
    _save_edited(f, data)
    return _serialized(f.id)


async def update_file(charity, file_id, data, reader):
    return await sync_to_async(_update_file_sync)(charity, file_id, data, reader)


def _with_tags(current: list | None, added: list[str]) -> list[str]:
    """The added tags after the existing ones, without blanks or duplicates."""
    return list(dict.fromkeys([*(current or []), *(tag.strip() for tag in added if tag.strip())]))


def _bulk_files_sync(charity, reader, ids, action: str, folder_id=None, tags=None) -> dict:
    # Files the person may not see or may not change fail like missing ones; the rest is done.
    files = {f.id: f for f in file_access.writable_files(reader, visible_files_sync(reader).filter(id__in=ids))}
    if action == "delete":
        CharityFile.objects.filter(id__in=list(files), charity=charity).update(is_deleted=True)
    elif action == "move":
        try:
            _ensure_may_place(reader, charity, {"folder_id": folder_id})
        except HTTPException:
            return {"succeeded": [], "failed": list(ids)}
        for f in files.values():
            _save_edited(f, {"folder_id": folder_id})
    else:
        for f in files.values():
            _save_edited(f, {"tags": _with_tags(f.tags, tags or [])})
    return {"succeeded": list(files), "failed": [i for i in ids if i not in files]}


async def bulk_files(charity, reader, ids, action: str, folder_id=None, tags=None) -> dict:
    return await sync_to_async(_bulk_files_sync)(charity, reader, ids, action, folder_id, tags)


def _soft_delete_file_sync(reader, file_id) -> bool:
    seen = visible_files_sync(reader).filter(id=file_id)
    if not seen.exists():
        return False
    if not file_access.writable_files(reader, seen).update(is_deleted=True):
        raise HTTPException(status_code=403, detail=PERMISSION_DENIED)
    return True


async def soft_delete_file(reader, file_id) -> bool:
    return await sync_to_async(_soft_delete_file_sync)(reader, file_id)


def _download_url_sync(reader, file_id) -> str:
    f = visible_files_sync(reader).filter(id=file_id).first()
    return file_download_url(f) if f else ""


async def download_url(reader, file_id) -> str:
    return await sync_to_async(_download_url_sync)(reader, file_id)
