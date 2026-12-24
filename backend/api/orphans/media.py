"""The file's images (sync services): the ID photo, for the file only, and images that do not show the face (drawing,
hands, from behind, from afar).

Uploads go through the shared pipeline first (images re-encoded: EXIF and location gone). The bytes are on the private
storage and open through per-viewer links (`apps.uploads.links` kind `orphan_media`, permissions and the section lock
re-checked at every request). `shareable` says whether an image may be used outside the file: it shows no face, is
approved, rests on an image-use consent in force and has not expired. No face recognition or biometric matching of any
kind.
"""

import mimetypes

from django.db import transaction
from django.utils import timezone

from apps.orphans import checklist, stepup
from apps.orphans import choices as c
from apps.orphans.models import OrphanChange, OrphanConsent, OrphanMedia

from .access import OrphanAccess
from .common import get_file
from .documents import file_extension, member_permissions
from .files import _refuse, view_for
from .serialize import View

LINK_KIND = "orphan_media"


def _link(media: OrphanMedia) -> str:
    from apps.uploads import links

    return links.mint(LINK_KIND, media.id)


def _shareable(media: OrphanMedia, today) -> bool:
    if media.kind not in c.FACELESS_KINDS or media.approved_at is None:
        return False
    if media.expires_on and media.expires_on < today:
        return False
    consent = media.consent
    return bool(
        consent
        and consent.purpose == c.ConsentPurpose.IMAGE_USE
        and checklist.consent_in_force(consent, today, media.orphan.child.date_of_birth)
    )


def media_out(media: OrphanMedia, view: View) -> dict:
    return {
        "id": media.id,
        "kind": media.kind,
        "url": _link(media),
        "content_type": media.content_type,
        "captured_on": media.captured_on,
        "consent_id": media.consent_id,
        "expires_on": media.expires_on,
        "expired": bool(media.expires_on and media.expires_on < view.today),
        "approved": media.approved_at is not None,
        "approved_by": {"id": media.approved_by.id, "name": media.approved_by.full_name} if media.approved_by else None,
        "approved_at": media.approved_at,
        "shareable": _shareable(media, view.today),
        "note": media.note,
        "created_at": media.created_at,
    }


def _media_qs(orphan):
    return orphan.media.select_related("consent", "approved_by")


def list_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    view = view_for(charity, access)
    return [media_out(m, view) for m in _media_qs(orphan)]


def _consent_of(orphan, consent_id):
    if not consent_id:
        return None
    consent = OrphanConsent.objects.filter(orphan=orphan, id=consent_id).first()
    if consent is None:
        _refuse("error.isolation.invalid_reference")
    if consent.purpose != c.ConsentPurpose.IMAGE_USE:
        _refuse("error.orphans.consent_wrong_purpose")
    return consent


def _attach(orphan, user, kind: str, meta: dict, upload: dict) -> OrphanMedia:
    """Inside the caller's transaction, with the file locked and edit access checked: one new image; an ID photo
    replaces the earlier ones (their bytes with them)."""
    from django.core.files.base import ContentFile

    media = OrphanMedia(
        orphan=orphan,
        kind=kind,
        content_type=upload["content_type"],
        captured_on=meta.get("captured_on"),
        expires_on=meta.get("expires_on"),
        consent=_consent_of(orphan, meta.get("consent_id")),
        note=(meta.get("note") or "").strip()[:300],
        created_by=user,
    )
    media.file.save(upload["filename"], ContentFile(upload["content"]), save=False)
    media.save()
    if kind == c.MediaKind.ID_PHOTO:
        # One ID photo per file: the earlier ones go (their bytes with them, `apps.files.stored_files`).
        for old in OrphanMedia.objects.filter(orphan=orphan, kind=kind).exclude(id=media.id):
            old.delete()
    OrphanChange.objects.create(
        orphan=orphan, action="media_added", fields=[{"field": f"media.{kind}", "hidden": True}], changed_by=user
    )
    return media


def create_sync(charity, user, access: OrphanAccess, orphan_id, kind: str, meta: dict, upload: dict) -> dict:
    if kind not in c.MediaKind.values:
        _refuse("error.orphans.invalid_media_kind")
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        media = _attach(orphan, user, kind, meta, upload)
    return media_out(
        OrphanMedia.objects.select_related("consent", "approved_by", "orphan__child").get(id=media.id),
        view_for(charity, access),
    )


def update_sync(charity, user, access: OrphanAccess, orphan_id, media_id, data: dict) -> dict:
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        media = OrphanMedia.objects.filter(orphan=orphan, id=media_id).first()
        if media is None:
            _refuse("error.orphans.media_not_found", 404)
        for name in ("captured_on", "expires_on"):
            if name in data:
                setattr(media, name, data[name])
        if "consent_id" in data:
            media.consent = _consent_of(orphan, data["consent_id"])
        if data.get("note") is not None:
            media.note = data["note"].strip()
        if data.get("approved") is True and media.approved_at is None:
            if media.kind not in c.FACELESS_KINDS:
                _refuse("error.orphans.id_photo_not_shareable")
            media.approved_by, media.approved_at = user, timezone.now()
        elif data.get("approved") is False:
            media.approved_by, media.approved_at = None, None
        media.save()
    return media_out(
        OrphanMedia.objects.select_related("consent", "approved_by", "orphan__child").get(id=media.id),
        view_for(charity, access),
    )


def delete_sync(charity, user, access: OrphanAccess, orphan_id, media_id) -> None:
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        media = OrphanMedia.objects.filter(orphan=orphan, id=media_id).first()
        if media is None:
            _refuse("error.orphans.media_not_found", 404)
        kind = media.kind
        media.delete()
        OrphanChange.objects.create(
            orphan=orphan, action="media_removed", fields=[{"field": f"media.{kind}", "hidden": True}], changed_by=user
        )


def link_target(media_id, user):
    """`apps.uploads.links` resolver for "orphan_media": still a member, still `orphans.program`, still an unlocked
    sign-in."""
    from apps.uploads.links import Target

    media = OrphanMedia.objects.filter(id=media_id).exclude(file="").select_related("orphan__charity").first()
    if media is None:
        return None
    charity = media.orphan.charity
    permissions = member_permissions(user, charity)
    if permissions is None or "orphans.program" not in permissions or not stepup.links_open(user.pk, charity.id):
        return None
    name = f"{media.kind}.{file_extension(media.file)}"
    return Target(field=media.file, name=name, mime=media.content_type or mimetypes.guess_type(name)[0] or "")
