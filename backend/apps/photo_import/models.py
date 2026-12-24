"""Photo import: paper forms, hand-kept lists and documents read by an AI model into drafts that a person corrects and
approves; nothing is saved into the records without that approval.

- `PhotoImportSettings` — the organization's switch (off by default).
- `PhotoImportDraft` — one draft of one person: its mode, its target (a round, a file + document type), the values
  read (`groups`, cleared on approval and rejection), what reading cost, and after approval the import batch it
  became. Visible to its uploader only.
- `PhotoImportPage` — one page image of a draft (private storage, the image exactly as it was sent) and its preview.
- `PhotoImportAccessLog` — append-only, content-free: every send, opening, approval, rejection, deletion and purge.

None of it is in the generic history or the Django admin.
"""

import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage


class Mode(models.TextChoices):
    FORM = "form", "Household assessment form"
    LIST = "list", "Hand-kept list"
    DOCUMENT = "document", "Document"


class DraftStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    READING = "reading", "Being read"
    READY = "ready", "In review"
    FAILED = "failed", "Could not be read"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


# Drafts whose pages and values the retention purge removes once they are older than the retention period.
UNAPPROVED = (DraftStatus.QUEUED, DraftStatus.READING, DraftStatus.READY, DraftStatus.FAILED, DraftStatus.REJECTED)


def _page_path(instance, filename):
    """Private storage, per organization, random folders: the name never carries a person's or a file's name."""
    extension = filename.rsplit(".", 1)[-1].lower()[:8] if "." in filename else "bin"
    return f"photo-import/{instance.draft.charity_id}/{uuid.uuid4().hex}/{uuid.uuid4().hex}.{extension}"


class PhotoImportSettings(models.Model):
    charity = models.OneToOneField("tenants.Charity", on_delete=models.CASCADE, related_name="photo_import_settings")
    enabled = models.BooleanField(default=False)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_at = models.DateTimeField(null=True, blank=True)


class PhotoImportDraft(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    # The uploader, the only person who sees, corrects and approves the draft.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    upload_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    mode = models.CharField(max_length=10, choices=Mode.choices)
    status = models.CharField(max_length=10, choices=DraftStatus.choices, default=DraftStatus.QUEUED)
    round = models.ForeignKey(
        "assessments.AssessmentRound", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # A document draft goes with the file it was made for.
    orphan = models.ForeignKey("orphans.OrphanFile", on_delete=models.CASCADE, null=True, blank=True, related_name="+")
    doc_type = models.CharField(max_length=24, blank=True, default="")
    # What was read: [{id, kind, fields: [{key, value, page, box, unsure, confirmed, edited}]}]. Cleared once approved
    # (the values then live in the records) or rejected.
    groups = models.JSONField(default=list, blank=True)
    # Notes from reading (codes only): rows beyond the limit, a page that does not look like the chosen type.
    notes = models.JSONField(default=list, blank=True)
    matches_type = models.BooleanField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, default="")
    # The read attempt: also the id of its usage record (`apps.vision.models.VisionUsage`).
    attempt_id = models.UUIDField(null=True, blank=True)
    model = models.CharField(max_length=80, blank=True, default="")
    cost_usd = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    reading_started_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    # The import batch an approved list / form became: its pages stay as source scans until it is rolled back.
    orphan_import = models.ForeignKey(
        "orphans.OrphanImport", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    assessment_import = models.ForeignKey(
        "assessments.AssessmentImport", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    # Content-free outcome of the approval: kind, batch id, counts, the document's file and type.
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["charity", "created_by", "created_at"], name="photo_draft_owner"),
            models.Index(fields=["status", "created_at"], name="photo_draft_status"),
        ]


class PhotoImportPage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    draft = models.ForeignKey(PhotoImportDraft, on_delete=models.CASCADE, related_name="pages")
    number = models.PositiveSmallIntegerField()
    # The page exactly as it was sent to the model (re-encoded, no metadata, downscaled to the model's image limits).
    file = models.FileField(storage=private_storage, upload_to=_page_path, max_length=255)
    preview = models.FileField(storage=private_storage, upload_to=_page_path, blank=True, default="", max_length=255)
    content_type = models.CharField(max_length=40, default="image/jpeg")
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    size = models.PositiveIntegerField(default=0)
    sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["draft", "number"], name="photo_page_number_once")]


class AccessLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("PhotoImportAccessLog rows are never updated")

    def delete(self):
        raise PermissionError("PhotoImportAccessLog rows are never deleted")

    def bulk_update(self, *args, **kwargs):
        raise PermissionError("PhotoImportAccessLog rows are never updated")


class PhotoImportAccessLog(models.Model):
    """Who sent, opened, approved, rejected or deleted which draft, when — never a value that was read."""

    class Action(models.TextChoices):
        SEND = "send", "Sent to Claude"
        OPENED = "opened", "Opened"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        DELETED = "deleted", "Deleted"
        PURGED = "purged", "Retention period ended"
        SWITCH_ON = "switch_on", "Switched on (organization)"
        SWITCH_OFF = "switch_off", "Switched off (organization)"

    objects = AccessLogQuerySet.as_manager()

    id = models.BigAutoField(primary_key=True)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    # Plain ids too: the row outlives the person's account and the draft.
    user_ref = models.UUIDField(null=True, blank=True)
    draft_ref = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=12, choices=Action.choices)
    mode = models.CharField(max_length=10, blank=True, default="")
    page_count = models.PositiveSmallIntegerField(default=0)
    page_sha256 = models.JSONField(default=list, blank=True)
    model = models.CharField(max_length=80, blank=True, default="")
    cost_usd = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    outcome = models.CharField(max_length=10, blank=True, default="")
    code = models.CharField(max_length=80, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at", "-id"]
        indexes = [models.Index(fields=["charity", "at"], name="photo_log_charity_at")]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("PhotoImportAccessLog rows are never updated")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("PhotoImportAccessLog rows are never deleted")
