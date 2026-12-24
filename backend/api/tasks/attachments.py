"""Task attachments: uploaded through the shared pipeline (`api.uploads.accept`), kept on the private storage and
opened only through per-viewer links (`apps.uploads.links`, kind "task")."""

from django.core.files.base import ContentFile

from apps.modules import gate
from apps.tasks import visibility
from apps.tasks.models import TaskAttachment
from apps.uploads import links, pipeline

MAX_BYTES = 20 * 1024 * 1024
UPLOAD_POLICY = pipeline.Policy(
    pipeline.DOCUMENTS | pipeline.MEDIA | pipeline.XML, MAX_BYTES, too_large=("error.tasks.attachment_too_large", 413)
)


def create_sync(task, user, upload: dict) -> TaskAttachment:
    attachment = TaskAttachment(
        task=task, name=upload["filename"], uploaded_by=user, mime_type=upload["content_type"], size=upload["size"]
    )
    attachment.file.save(upload["filename"], ContentFile(upload["content"]), save=True)
    return attachment


def file_name(attachment: TaskAttachment) -> str:
    return attachment.name or attachment.file.name.rsplit("/", 1)[-1]


def link_url(attachment: TaskAttachment) -> str:
    return links.mint("task", attachment.id)


def link_target(attachment_id, user):
    """`apps.uploads.links` resolver: the attachment, if `user` may still read its task now (an active owner, or an
    active member with `tasks.view`)."""
    attachment = TaskAttachment.objects.filter(id=attachment_id).select_related("task__charity").first()
    if attachment is None or not visibility.may_read(attachment.task.charity, user):
        return None
    if gate.charity_access_sync(attachment.task.charity_id).blocked:
        return None
    return links.Target(
        field=attachment.file,
        name=file_name(attachment),
        mime=attachment.mime_type or "application/octet-stream",
    )
