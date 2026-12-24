"""`record_destruction`: add one deletion's counts to the organization's row for today and this trigger."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.destruction.models import DestructionRecord

METHOD_MAX = DestructionRecord._meta.get_field("method").max_length


def _merged_method(current: str, method: str) -> str:
    """Every method the day's row was made by ("anonymise,delete"), so none is misstated."""
    methods = [name for name in current.split(",") if name]
    if method and method not in methods:
        methods.append(method)
    return ",".join(methods)[:METHOD_MAX]


def record_destruction(charity_id, trigger: str, counts: dict, *, method: str, run_by: str, started_at=None):
    """Counts of zero are not recorded; without any count there is no row (None)."""
    counts = {key: int(value) for key, value in counts.items() if value}
    if not counts:
        return None
    now = timezone.now()
    day = timezone.localdate(now)
    started_at = started_at or now
    for _attempt in range(2):
        try:
            with transaction.atomic():
                row = (
                    DestructionRecord.objects.select_for_update()
                    .filter(charity_ref_id=charity_id, day=day, trigger=trigger)
                    .first()
                )
                if row is None:
                    return DestructionRecord.objects.create(
                        charity_ref_id=charity_id,
                        day=day,
                        trigger=trigger,
                        counts=counts,
                        method=method,
                        run_by=run_by,
                        started_at=started_at,
                        completed_at=now,
                    )
                merged = dict(row.counts or {})
                for key, value in counts.items():
                    merged[key] = int(merged.get(key, 0)) + value
                row.counts = merged
                row.method = _merged_method(row.method, method)
                row.completed_at = now
                row.save(update_fields=["counts", "method", "completed_at"])
                return row
        except IntegrityError:
            continue  # two writers created today's row at once: the second adds to it
    raise RuntimeError("could not record the destruction")
