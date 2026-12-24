import uuid

from django.conf import settings
from django.core.signals import setting_changed
from django.db import models
from django.dispatch import receiver
from django.utils.functional import LazyObject, empty


def private_file_path(instance, filename):
    """One random directory per file so equal names never collide."""
    return f"files/{instance.charity_id}/{uuid.uuid4().hex}/{filename}"


class _PrivateStorage(LazyObject):
    """Resolves STORAGES["private"] on first use, and again after the setting changes.

    Django evaluates a FileField's storage callable once, at model load; a lazy
    proxy keeps the field following the configured backend (tests repoint it at
    a temp dir, production may swap in a private bucket).
    """

    def _setup(self):
        from django.core.files.storage import storages

        self._wrapped = storages["private"]


_private_storage = _PrivateStorage()


@receiver(setting_changed)
def _reset_private_storage(*, setting, **kwargs):
    if setting == "STORAGES":
        _private_storage._wrapped = empty


def private_storage():
    """The never-publicly-served storage for an organization's files (see STORAGES["private"])."""
    return _private_storage


# An organization's first folders. The order doubles as sort_order.
DEFAULT_CHARITY_FOLDERS = ["⚖️ Legal", "🏢 Office Documents", "📋 Templates", "📝 Meeting Notes"]


class FileFolder(models.Model):
    """A folder of the organization; nests via `parent`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="file_folders")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children")
    name = models.CharField(max_length=100)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(fields=["charity", "parent", "name"], name="unique_folder_per_parent"),
            # The rule above does not cover root folders: databases treat two empty parents as different.
            models.UniqueConstraint(
                fields=["charity", "name"], condition=models.Q(parent__isnull=True), name="unique_root_folder"
            ),
        ]

    def __str__(self):
        return self.name


class CharityFile(models.Model):
    """A stored file and what the organization knows about it: tags, expiry, sensitivity, the record it belongs to.

    The bytes are on the private storage (local disk or S3) and leave only through signed links.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="files")
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to=private_file_path, storage=private_storage)

    folder = models.ForeignKey(FileFolder, on_delete=models.SET_NULL, null=True, blank=True, related_name="files")
    mime_type = models.CharField(max_length=128, blank=True, default="")
    size = models.BigIntegerField(null=True, blank=True)
    tags = models.JSONField(default=list, blank=True)
    note = models.TextField(blank=True, default="")
    expires_at = models.DateField(null=True, blank=True, help_text="Validity deadline for compliance documents.")
    is_sensitive = models.BooleanField(default=False)

    # The record the file belongs to. Its module's view permission is needed to see the file (`api.files.access`).
    task = models.ForeignKey("tasks.Task", on_delete=models.SET_NULL, null=True, blank=True, related_name="files")
    volunteer = models.ForeignKey(
        "volunteers.Volunteer", on_delete=models.SET_NULL, null=True, blank=True, related_name="files"
    )
    beneficiary = models.ForeignKey(
        "beneficiaries.Beneficiary", on_delete=models.SET_NULL, null=True, blank=True, related_name="files"
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["charity", "expires_at"]),
            models.Index(fields=["charity", "is_deleted"]),
        ]

    def __str__(self):
        return self.name
