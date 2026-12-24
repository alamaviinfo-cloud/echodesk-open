"""A volunteer's papers: documents (ID and passport copies, background checks, CVs) and certification
scans live on the private storage and open only through per-viewer links (`apps.uploads.links`, kinds
"volunteer_doc" / "volunteer_cert"). The link is checked again at every request: the viewer must still be active
staff of the volunteer's organization with the right to see it, and the volunteer record must still be open.

- Documents: owners, `volunteers.view_sensitive` (the same people who see the ID number) or
  `volunteers.manage_documents` (who upload and delete them). Others see the row without a link.
- Certification scans: whoever may open the volunteer (`volunteers.view`).
"""

import mimetypes

from apps.modules import gate
from apps.rbac.services import RBACService
from apps.uploads import links
from apps.volunteers.models import VolunteerCertification, VolunteerDocument

DOCUMENT_READERS = ("volunteers.view_sensitive", "volunteers.manage_documents")
CERTIFICATION_READERS = ("volunteers.view",)


def document_url(document: VolunteerDocument, *, may_open: bool) -> str:
    return links.mint("volunteer_doc", document.id) if document.file and may_open else ""


def certification_url(certification: VolunteerCertification) -> str:
    return links.mint("volunteer_cert", certification.id) if certification.document else ""


def _staff_may(user, charity, codenames) -> bool:
    """Both checks count an active membership only. A link has no gate in front of it, so the module is asked here."""
    if not gate.module_enabled_sync(charity.pk, "volunteers"):
        return False
    return RBACService.is_owner(user, charity) or RBACService.has_any_permission(user, charity, list(codenames))


def _target(field):
    name = field.name.rsplit("/", 1)[-1]
    return links.Target(field=field, name=name, mime=mimetypes.guess_type(name)[0] or "application/octet-stream")


def document_target(document_id, user):
    """`apps.uploads.links` resolver for "volunteer_doc"."""
    document = (
        VolunteerDocument.objects.filter(id=document_id, volunteer__is_deleted=False)
        .exclude(file="")
        .select_related("volunteer__charity")
        .first()
    )
    if document is None or not _staff_may(user, document.volunteer.charity, DOCUMENT_READERS):
        return None
    return _target(document.file)


def certification_target(certification_id, user):
    """`apps.uploads.links` resolver for "volunteer_cert"."""
    certification = (
        VolunteerCertification.objects.filter(id=certification_id, volunteer__is_deleted=False)
        .exclude(document="")
        .select_related("volunteer__charity")
        .first()
    )
    if certification is None or not _staff_may(user, certification.volunteer.charity, CERTIFICATION_READERS):
        return None
    return _target(certification.document)
