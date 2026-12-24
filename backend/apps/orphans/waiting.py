"""The waiting list: accepted children whose support has not started yet, best first.

On it: `status == active` and `waiting_since` set, of one organization. A file joins when it is accepted (unless the
decider says otherwise) or when someone puts it on the list by hand, and leaves when someone takes it off or the child
leaves the programme. Order: the priority score (stored base + waiting points for `today`) highest first, unscored files
after every scored one; then the longest wait; then `file_number`.

The score orders the list; it never accepts or rejects anyone.
"""

from datetime import date

from . import choices as c
from . import scoring
from .codes import settings_for
from .dates import charity_today
from .models import OrphanFile

MAX_LIMIT = 500


def score_of(orphan):
    """The stored score row, or None (never computed yet)."""
    try:
        return orphan.score
    except OrphanFile.score.RelatedObjectDoesNotExist:
        return None


def _ranked(charity, today: date) -> list[tuple[OrphanFile, int | None]]:
    settings = settings_for(charity)
    files = (
        OrphanFile.objects.filter(charity=charity, status=c.ProgramStatus.ACTIVE, waiting_since__isnull=False)
        .select_related("child", "household", "responsible_worker", "score")
        .order_by("file_number")
    )
    rows = [(orphan, scoring.total(orphan, score_of(orphan), settings, today)) for orphan in files]
    rows.sort(key=lambda row: (row[1] is None, -(row[1] or 0), row[0].waiting_since, row[0].file_number))
    return rows


def waiting_list(charity, *, today: date | None = None, limit: int | None = None) -> list[dict]:
    """The files on the list with their rank and score."""
    from api.orphans.files import know_ages
    from api.orphans.serialize import View, row_full

    today = today or charity_today(charity)
    rows = _ranked(charity, today)
    if limit is not None:
        rows = rows[: max(0, min(limit, MAX_LIMIT))]
    view = View(today=today, settings=settings_for(charity), access=None)
    know_ages(view, [orphan.child for orphan, _ in rows])
    return [
        {**row_full(orphan, view), "rank": rank, "score": total, "scored": total is not None}
        for rank, (orphan, total) in enumerate(rows, start=1)
    ]
