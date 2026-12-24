"""Membership "last seen" stamps (shown to the platform admin in the Django admin)."""

import time

from django.utils import timezone

from apps.tenants.models import Membership

TOUCH_INTERVAL_SECONDS = 300.0

# (user_id, charity_id) → monotonic time of the last write, so a busy user costs
# one UPDATE per interval instead of one per request.
_last_touch: dict[tuple[str, str], float] = {}


async def touch_membership(user_id, charity_id) -> None:
    key = (str(user_id), str(charity_id))
    now = time.monotonic()
    last = _last_touch.get(key)
    if last is not None and now - last < TOUCH_INTERVAL_SECONDS:
        return
    _last_touch[key] = now
    await Membership.objects.filter(user_id=user_id, charity_id=charity_id).aupdate(last_seen_at=timezone.now())
