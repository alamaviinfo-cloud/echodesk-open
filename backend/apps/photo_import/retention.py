"""What the photo import keeps, and for how long.

- An unapproved draft (queued, reading, ready, failed, rejected) older than the retention period goes whole: its row,
  pages, previews, values and storage objects (`apps.files.stored_files` deletes the bytes once the row goes), with
  a destruction record and a content-free access-log row.
- A rejected draft loses its values and pages at once (`drop_pages`); the row stays until the purge.
- An approved list or form keeps its pages as source scans of the import batch until the batch is rolled back or
  any record it made is gone (`sweep_sources`, and the receivers on the batch models at once). Meanwhile only the
  narrowest sight of the mode sees them (`Caller.sees_sources`).
"""

from collections import Counter
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.destruction.models import DestructionRecord
from apps.destruction.records import record_destruction

from . import log
from .conf import settings
from .models import UNAPPROVED, DraftStatus, PhotoImportDraft, PhotoImportPage

Trigger = DestructionRecord.Trigger
RUN_BY = "photo_import"


def page_counts(pages) -> dict:
    rows = list(pages.values_list("preview", flat=True))
    return {"photo_import_pages": len(rows), "photo_import_previews": sum(1 for preview in rows if preview)}


def drop_pages(draft_ids, *, charity_id, trigger: str, method: str = "delete") -> int:
    """Delete the pages (and their bytes, after commit) of these drafts; one destruction record. Answers the count."""
    pages = PhotoImportPage.objects.filter(draft_id__in=list(draft_ids))
    counts = page_counts(pages)
    if not counts["photo_import_pages"]:
        return 0
    with transaction.atomic():
        for page in pages:  # row by row: each row's post_delete removes its stored bytes
            page.delete()
        record_destruction(charity_id, trigger, counts, method=method, run_by=RUN_BY)
    return counts["photo_import_pages"]


def expiry_cutoff(now=None):
    return (now or timezone.now()) - timedelta(days=settings.retention_days)


def purge(now=None) -> dict:
    """Unapproved drafts past the retention period, every organization. Answers counts per organization id."""
    done: Counter = Counter()
    stale = PhotoImportDraft.objects.filter(status__in=UNAPPROVED, created_at__lt=expiry_cutoff(now))
    for draft in stale.only("id", "charity", "mode").iterator(chunk_size=200):
        with transaction.atomic():
            locked = PhotoImportDraft.objects.select_for_update().filter(pk=draft.pk, status__in=UNAPPROVED).first()
            if locked is None:
                continue
            pages = PhotoImportPage.objects.filter(draft=locked)
            counts = {"photo_import_drafts": 1, **page_counts(pages)}
            if locked.groups:
                counts["photo_import_values"] = 1
            log.write(locked.charity_id, log.Action.PURGED, draft=locked, page_hashes=log.page_hashes(locked))
            for page in pages:
                page.delete()
            locked.delete()
            record_destruction(locked.charity_id, Trigger.PURGE, counts, method="delete", run_by=RUN_BY)
        done[str(draft.charity_id)] += 1
    return dict(done)


def _source_gone(draft: PhotoImportDraft) -> bool:
    from apps.assessments.models import AssessmentImport, HouseholdAssessment
    from apps.orphans.models import OrphanFile, OrphanImport

    # Any record of the batch gone (a file deleted, an assessment removed) takes the scans: they may show its values.
    if draft.orphan_import_id:
        batch = draft.orphan_import
        made = (draft.result or {}).get("created", 0)
        left = OrphanFile.objects.filter(charity_id=draft.charity_id, import_batch=batch).count()
        return batch.state == OrphanImport.State.ROLLED_BACK or not left or left < made
    if draft.assessment_import_id:
        batch = draft.assessment_import
        created = batch.assessments_created or []
        left = HouseholdAssessment.objects.filter(charity_id=draft.charity_id, id__in=created).count()
        return batch.status == AssessmentImport.Status.ROLLED_BACK or not left or left < len(created)
    return True  # approved with nothing to be the source of


def sweep_sources() -> int:
    """Approved drafts whose batch was rolled back or whose records are all gone lose their source scans."""
    dropped = 0
    approved = (
        PhotoImportDraft.objects.filter(status=DraftStatus.APPROVED, pages__isnull=False)
        .select_related("orphan_import", "assessment_import")
        .distinct()
    )
    for draft in approved.iterator(chunk_size=200):
        if _source_gone(draft):
            dropped += drop_pages([draft.pk], charity_id=draft.charity_id, trigger=Trigger.ORPHAN)
    return dropped


def batch_rolled_back(*, orphan_import_id=None, assessment_import_id=None) -> None:
    """A rolled-back batch takes the source scans of the draft it came from (after its transaction commits)."""
    drafts = PhotoImportDraft.objects.filter(status=DraftStatus.APPROVED)
    if orphan_import_id is not None:
        drafts = drafts.filter(orphan_import_id=orphan_import_id)
    else:
        drafts = drafts.filter(assessment_import_id=assessment_import_id)
    for draft_id, charity_id in drafts.values_list("id", "charity_id"):
        drop_pages([draft_id], charity_id=charity_id, trigger=Trigger.ORPHAN)
