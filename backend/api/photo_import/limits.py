"""The photo import's own limits: pages per upload and per day. The spending caps are the AI layer's (`apps.vision`);
the status shows both.
"""

from django.db.models import Sum
from django.utils import timezone
from fastapi import HTTPException

from apps.autonotify.times import day_bounds
from apps.photo_import.conf import settings
from apps.photo_import.models import DraftStatus, PhotoImportAccessLog, PhotoImportPage, PhotoImportSettings
from apps.vision import ledger
from config import settings as app_settings

DAILY_PAGES_REACHED = "error.photo_import.daily_pages_reached"
TOO_MANY_PAGES = "error.photo_import.too_many_pages"


def pages_today_sync(charity) -> int:
    """Pages sent to the model since midnight in the organization's own time zone, and those still waiting to go.
    What was sent is counted from the access log: deleting a draft does not give its pages back."""
    start, _ = day_bounds(charity, timezone.now())
    sends = PhotoImportAccessLog.objects.filter(charity=charity, action=PhotoImportAccessLog.Action.SEND, at__gte=start)
    waiting = PhotoImportPage.objects.filter(
        draft__charity=charity, draft__status__in=(DraftStatus.QUEUED, DraftStatus.READING)
    )
    return (sends.aggregate(pages=Sum("page_count"))["pages"] or 0) + waiting.count()


def ensure_pages_allowed_sync(charity, pages: int) -> None:
    if pages > settings.pages_per_upload:
        raise HTTPException(status_code=413, detail=TOO_MANY_PAGES)
    if pages_today_sync(charity) + pages > settings.pages_per_day:
        raise HTTPException(status_code=429, detail=DAILY_PAGES_REACHED)


def settings_row_sync(charity, *, for_update: bool = False) -> PhotoImportSettings:
    """The organization's settings row (made on first use; locked by primary key when asked)."""
    row, _ = PhotoImportSettings.objects.get_or_create(charity=charity)
    if for_update:
        row = PhotoImportSettings.objects.select_for_update().get(pk=row.pk)
    return row


def limits_out_sync(charity) -> dict:
    return {
        "pages_per_upload": settings.pages_per_upload,
        "max_file_mb": settings.max_file_mb,
        "max_upload_mb": settings.max_upload_mb,
        "pages_per_day": settings.pages_per_day,
        "pages_today": pages_today_sync(charity),
        "monthly_cap_usd": f"{app_settings.ai.monthly_cap_usd:.2f}",
        "month_spend_usd": f"{ledger.month_spend(charity.id):.2f}",
        "retention_days": settings.retention_days,
    }
