"""The documents checklist of a file (sync services) and its private files.

Every document type has one row once anything is recorded for it (present, dates, verification, the file). The file
itself is on the private storage (`OrphanDocument.file`) and opens only through `open_sync`: `orphans.identity`,
an unlocked section on this sign-in, one access-log row per open; the answer is a per-viewer link (`apps.uploads.links`,
kind `orphan_document`) that re-checks the permissions at every request.
"""

import mimetypes

from django.db import transaction
from django.utils import timezone

from apps.files.stored_files import delete_later
from apps.orphans import checklist, stepup
from apps.orphans import choices as c
from apps.orphans.models import OrphanAccessLog, OrphanChange, OrphanDocument

from . import serialize
from .access import OrphanAccess
from .common import get_file
from .files import _log_access, _refuse, view_for

LINK_KIND = "orphan_document"


def _rows(orphan) -> dict:
    return {row.doc_type: row for row in orphan.documents.select_related("verified_by")}


def list_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    view = view_for(charity, access)
    rows = _rows(orphan)
    required = checklist.required_documents(orphan)
    return [serialize.document_out(rows.get(t), t, t in required, view) for t in c.DocumentType.values]


def _row_for_update(orphan, doc_type: str) -> OrphanDocument:
    row, _ = OrphanDocument.objects.select_for_update().get_or_create(orphan=orphan, doc_type=doc_type)
    return row


def _book(orphan, user, doc_type: str, action: str) -> None:
    OrphanChange.objects.create(
        orphan=orphan, action=action, fields=[{"field": f"document.{doc_type}", "hidden": True}], changed_by=user
    )


def update_sync(charity, user, access: OrphanAccess, orphan_id, doc_type: str, data: dict) -> list[dict]:
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        row = _row_for_update(orphan, doc_type)
        for name in ("present", "issued_on", "valid_until", "note"):
            if name in data and data[name] is not None:
                setattr(row, name, data[name].strip() if name == "note" else data[name])
        for name in ("issued_on", "valid_until"):
            if name in data and data[name] is None:
                setattr(row, name, None)
        if data.get("verified") is True and not row.verified_at:
            row.verified_by, row.verified_at = user, timezone.now()
            row.present = True
        elif data.get("verified") is False:
            row.verified_by, row.verified_at = None, None
        if row.valid_until and row.issued_on and row.valid_until < row.issued_on:
            _refuse("error.orphans.invalid_dates")
        row.updated_by = user
        row.save()
        _book(orphan, user, doc_type, "document")
    return list_sync(charity, access, orphan_id)


def _store(row: OrphanDocument, upload: dict) -> None:
    """The document's bytes on the private storage; the earlier file goes once the transaction commits."""
    from django.core.files.base import ContentFile

    delete_later(row.file.storage, row.file.name)
    row.file.save(upload["filename"], ContentFile(upload["content"]), save=False)


def attach_sync(charity, user, access: OrphanAccess, orphan_id, doc_type: str, upload: dict) -> list[dict]:
    """Store the uploaded file (already through the upload pipeline) as this type's document; marks it present."""
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        row = _row_for_update(orphan, doc_type)
        _store(row, upload)
        row.content_type = upload["content_type"]
        row.present = True
        row.updated_by = user
        row.save()
        _book(orphan, user, doc_type, "document_file")
    return list_sync(charity, access, orphan_id)


def remove_file_sync(charity, user, access: OrphanAccess, orphan_id, doc_type: str) -> list[dict]:
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        row = OrphanDocument.objects.filter(orphan=orphan, doc_type=doc_type).first()
        if row is None or not row.file:
            _refuse("error.orphans.document_not_found", 404)
        delete_later(row.file.storage, row.file.name)
        row.file = ""
        row.content_type = ""
        row.updated_by = user
        row.save()
        _book(orphan, user, doc_type, "document_file_removed")
    return list_sync(charity, access, orphan_id)


def open_sync(charity, access: OrphanAccess, orphan_id, doc_type: str) -> dict:
    """A per-viewer link to the document's file; identity holders on an unlocked sign-in, logged."""
    from apps.uploads import links

    access.require_identity()
    orphan = get_file(charity, orphan_id)
    row = OrphanDocument.objects.filter(orphan=orphan, doc_type=doc_type).exclude(file="").first()
    if row is None:
        _refuse("error.orphans.document_not_found", 404)
    url = links.mint(LINK_KIND, row.id)
    if not url:
        _refuse("error.orphans.forbidden", 403)
    _log_access(charity, access, orphan, OrphanAccessLog.Action.DOCUMENT, doc_type)
    return {"url": url, "content_type": row.content_type}


def file_extension(field) -> str:
    return field.name.rsplit(".", 1)[-1]


def document_name(row, orphan) -> str:
    return f"{orphan.file_number}-{row.doc_type}.{file_extension(row.file)}"


def missing_sync(charity, access: OrphanAccess) -> list[dict]:
    """Files with a required document missing, expired or expiring (the documents screen's list)."""
    from .files import open_items_sync

    return [item for item in open_items_sync(charity, access) if item["documents"]]


def member_permissions(user, charity) -> frozenset[str] | None:
    """The viewer's permissions while they are an active member of an organization that has the module on."""
    from apps.modules.gate import module_enabled_sync
    from apps.rbac.services import RBACService
    from apps.tenants.models import Membership

    if not module_enabled_sync(charity.id, "orphans"):
        return None
    if not Membership.objects.filter(user=user, charity=charity, status=Membership.Status.ACTIVE).exists():
        return None
    return frozenset(RBACService.get_user_permissions(user, charity))


def link_target(document_id, user):
    """`apps.uploads.links` resolver for "orphan_document": still a member, still `orphans.program` +
    `orphans.identity`, still an unlocked sign-in."""
    from apps.uploads.links import Target

    row = OrphanDocument.objects.filter(id=document_id).exclude(file="").select_related("orphan__charity").first()
    if row is None:
        return None
    permissions = member_permissions(user, row.orphan.charity)
    if permissions is None or not {"orphans.program", "orphans.identity"} <= permissions:
        return None
    if not stepup.links_open(user.pk, row.orphan.charity_id):
        return None
    name = document_name(row, row.orphan)
    return Target(field=row.file, name=name, mime=row.content_type or mimetypes.guess_type(name)[0] or "")
