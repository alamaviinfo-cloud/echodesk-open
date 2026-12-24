"""The orphan section lock: the children's files open only on a sign-in whose person proved who they are recently.

- `POST C/orphans/step-up {password?, code?}` checks the person's two-factor code (two-factor on) or password and opens
  the section on this sign-in (the refresh-token family of the access token, `apps.common.session.current()`) for
  `MINUTES`. Every request through the gate (`api.orphans.unlock`) moves the end to `MINUTES` after it, but never past
  `MAX_HOURS` after the check itself.
- Another device of the same person unlocks on its own, and a new sign-in starts locked. The unlock ends with its
  sign-in: signing out, a revoked device or a changed password closes the section at once, even though the access token
  lives on for some minutes.
- `DELETE C/orphans/step-up` locks every sign-in of the person in the organization at once.
- Five wrong tries in 15 minutes and the person waits.
- Unlocks, failed tries and locks are rows of `OrphanAccessLog` (ids and codes only, never what was typed).

The lock is always on: there is no setting that turns it off, and a request that names no sign-in never opens anything.
"""

import uuid
from datetime import timedelta

from django.utils import timezone

from api.ratelimit import RATE_LIMITED, RateLimit
from apps.common import session
from apps.orphans.errors import OrphanError

STEP_UP_REQUIRED = "error.orphans.step_up_required"
STEP_UP_FAILED = "error.orphans.step_up_failed"
# The account has neither a password nor two-factor: there is nothing to check, so the section stays closed.
STEP_UP_UNAVAILABLE = "error.orphans.step_up_unavailable"
# The access token names no sign-in: there is nothing to bind an unlock to.
SIGN_IN_AGAIN = "error.orphans.sign_in_again"

PASSWORD, TWO_FACTOR, UNAVAILABLE = "password", "two_factor", "unavailable"

ATTEMPTS = RateLimit("orphans-step-up", limit=5, window_seconds=900)

MINUTES = 15
# However busy the sign-in stays, an unlock ends this long after the password or code was checked.
MAX_HOURS = 12
# Write the slid end at most once a minute: every request reads the row, few have to touch it.
SLIDE_EVERY_SECONDS = 60


def method_for(user) -> str:
    """How the person proves who they are: two_factor, password or unavailable."""
    from apps.accounts import two_factor

    if user is None:
        return UNAVAILABLE
    if two_factor.is_enabled(user):
        return TWO_FACTOR
    return PASSWORD if user.has_usable_password() else UNAVAILABLE


def _living(refs, user_id) -> set[str]:
    """Of these sign-ins, the ones that exist, are the person's and have not ended (signed out, revoked, run out)."""
    from apps.accounts.models import RefreshTokenFamily

    ids = []
    for ref in refs:
        try:
            ids.append(uuid.UUID(str(ref)))
        except ValueError:
            continue  # not a sign-in id: never opens anything
    if not ids:
        return set()
    alive = RefreshTokenFamily.objects.filter(
        id__in=ids, user_id=user_id, revoked_at__isnull=True, expires_at__gt=timezone.now()
    )
    return {str(pk) for pk in alive.values_list("id", flat=True)}


def _end(row):
    return min(row.expires_at, row.verified_at + timedelta(hours=MAX_HOURS))


def _open_row(user_id, charity_id):
    """This request's sign-in's unlock while it is in force, else None."""
    from apps.orphans.models import OrphanStepUp

    ref = session.current()
    if user_id is None or charity_id is None or not ref:
        return None
    row = OrphanStepUp.objects.filter(user_id=user_id, charity_id=charity_id, session_ref=ref).first()
    if row is None or _end(row) <= timezone.now() or not _living([ref], user_id):
        return None
    return row


def is_open(user_id, charity_id) -> bool:
    """Whether this request's sign-in is unlocked now (no sliding)."""
    return _open_row(user_id, charity_id) is not None


def require(user_id, charity_id) -> None:
    """The gate: this sign-in is unlocked; the unlock then slides to `MINUTES` from now."""
    from apps.orphans.models import OrphanStepUp

    row = _open_row(user_id, charity_id)
    if row is None:
        raise OrphanError(STEP_UP_REQUIRED, 403)
    new_end = timezone.now() + timedelta(minutes=MINUTES)
    if new_end - row.expires_at >= timedelta(seconds=SLIDE_EVERY_SECONDS):
        # Compare-and-set on the end just read: a lock from another tab in between changed it and wins.
        OrphanStepUp.objects.filter(pk=row.pk, expires_at=row.expires_at).update(expires_at=new_end)


def links_open(user_id, charity_id) -> bool:
    """For the per-viewer file links (`apps.uploads.links` resolvers): a link carries no sign-in, so it serves only
    while some living sign-in of the person is unlocked in the organization (a lock ends them all)."""
    from apps.orphans.models import OrphanStepUp

    if user_id is None or charity_id is None:
        return False
    now = timezone.now()
    rows = OrphanStepUp.objects.filter(user_id=user_id, charity_id=charity_id, expires_at__gt=now)
    refs = [row.session_ref for row in rows if _end(row) > now]
    return bool(refs) and bool(_living(refs, user_id))


def status(user, charity_id) -> dict:
    row = _open_row(user.pk if user else None, charity_id)
    return {
        "method": method_for(user),
        "unlocked_until": _end(row).isoformat() if row else None,
        "minutes": MINUTES,
    }


def verify(charity, user, *, password: str = "", code: str = "") -> dict:
    """Check the password or code and open the section on this sign-in → `{method, unlocked_until}`."""
    from apps.accounts import two_factor
    from apps.orphans.models import OrphanAccessLog, OrphanStepUp

    method = method_for(user)
    if method == UNAVAILABLE:
        raise OrphanError(STEP_UP_UNAVAILABLE, 400)
    ref = session.current()
    if not ref or not _living([ref], user.pk):
        raise OrphanError(SIGN_IN_AGAIN, 400)
    if not ATTEMPTS.hit(str(user.pk)):
        # Not logged: the five wrong tries before it are, and an unbounded flood would bury the view rows.
        raise OrphanError(RATE_LIMITED, 429)
    ok = two_factor.verify(user, code or "") if method == TWO_FACTOR else user.check_password(password or "")
    if not ok:
        _log(charity, user.pk, OrphanAccessLog.Action.STEP_UP_FAILED, method)
        raise OrphanError(STEP_UP_FAILED, 400)
    ATTEMPTS.reset(str(user.pk))  # only wrong tries count towards the limit
    now = timezone.now()
    expires = now + timedelta(minutes=MINUTES)
    OrphanStepUp.objects.update_or_create(
        user_id=user.pk,
        charity_id=charity.id,
        session_ref=ref,
        defaults={"method": method, "verified_at": now, "expires_at": expires},
    )
    _log(charity, user.pk, OrphanAccessLog.Action.STEP_UP, method)
    return {"method": method, "unlocked_until": expires.isoformat()}


def lock(charity, user) -> None:
    """Every sign-in of the person in this organization locks now."""
    from apps.orphans.models import OrphanAccessLog, OrphanStepUp

    OrphanStepUp.objects.filter(user_id=user.pk, charity_id=charity.id).update(expires_at=timezone.now())
    _log(charity, user.pk, OrphanAccessLog.Action.LOCK)


def _log(charity, user_id, action: str, detail: str = "") -> None:
    from apps.orphans.models import OrphanAccessLog

    OrphanAccessLog.objects.create(charity=charity, user_id=user_id, user_ref=user_id, action=action, detail=detail)


def log_file(charity, user_id, orphan, action: str, detail: str = "") -> None:
    """An access row about one file (`orphan` None: about a list)."""
    from apps.orphans.models import OrphanAccessLog

    OrphanAccessLog.objects.create(
        charity=charity,
        orphan=orphan,
        orphan_ref=getattr(orphan, "id", None),
        file_number=getattr(orphan, "file_number", "") or "",
        user_id=user_id,
        user_ref=user_id,
        action=action,
        detail=detail[:300],
    )
