"""Personal files go with their records.

The private file fields below hold a person's papers (ID and passport copies, background checks, CVs, certificates)
or signatures. When their row is deleted — by its own route, a cascade (a volunteer's hard delete, an
organization's deletion) or an undo — the stored file is deleted too, once the transaction commits; a replaced file
is deleted by the code that replaces it (`delete_later`). The change history keeps neither their names nor a way to
bring a deleted row's file back (`apps.history.registry`: `sensitive`, `restorable`).
"""

import logging
from functools import partial

from django.db import transaction
from django.db.models.signals import post_delete

logger = logging.getLogger(__name__)

PRIVATE_PERSONAL_FILES = (
    ("volunteers.VolunteerDocument", "file"),
    ("volunteers.VolunteerCertification", "document"),
    ("beneficiaries.Distribution", "signature"),
    # Survey photos and signatures may show people, their homes and papers.
    ("surveys.SurveyMedia", "file"),
    # A child's documents and images.
    ("orphans.OrphanDocument", "file"),
    ("orphans.OrphanMedia", "file"),
    # A household assessment's consent signature.
    ("assessments.HouseholdAssessment", "consent_signature"),
    # Photographed forms, lists and documents of children and households.
    ("photo_import.PhotoImportPage", "file"),
    ("photo_import.PhotoImportPage", "preview"),
)


def delete_later(storage, name: str) -> None:
    """Delete a stored file once the current transaction commits (at once outside one). Never raises: a file
    left behind is logged, the request still succeeds."""
    if name:
        transaction.on_commit(partial(_delete, storage, name), robust=True)


def _delete(storage, name: str) -> None:
    try:
        storage.delete(name)
    except Exception:
        logger.exception("stored file %s could not be deleted", name)


def _goes_with_its_row(field_name, sender, instance, **kwargs):
    stored = getattr(instance, field_name)
    if stored:
        delete_later(stored.storage, stored.name)


def connect() -> None:
    for label, field_name in PRIVATE_PERSONAL_FILES:
        post_delete.connect(
            partial(_goes_with_its_row, field_name),
            sender=label,
            weak=False,
            dispatch_uid=f"stored-file-goes-with-row-{label}.{field_name}",
        )
