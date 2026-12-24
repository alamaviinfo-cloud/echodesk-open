"""The volunteer application rules the services fire (`apps/applications/autonotify.py`), always inside the
transaction that made the change; the e-mails go after commit.

The applicant's reference code is never e-mailed for an application that matched someone already known, and to one
address at most once in 10 minutes and 5 times in 30 days: the address is whatever was typed in a public form, so
without a limit the form could flood someone's mailbox.
"""

from api.ratelimit import RateLimit
from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.applications.notify_sources import WELCOMED, applicant
from apps.autonotify.engine import fire

# Keys are hashed (`api.ratelimit`): no address is written to the cache.
TO_ADDRESS_GAP = RateLimit("application-mail-gap", limit=1, window_seconds=10 * 60)
TO_ADDRESS_PERIOD = RateLimit("application-mail-period", limit=5, window_seconds=30 * 24 * 3600)


def _may_send_to(address: str) -> bool:
    address = address.strip().lower()
    return TO_ADDRESS_GAP.hit(address) and TO_ADDRESS_PERIOD.hit(address)


def _is_volunteer(submission: ApplicationSubmission) -> bool:
    return submission.kind == ApplicationForm.Kind.VOLUNTEER


def submitted(submission: ApplicationSubmission) -> None:
    """A new application: the reviewers' notice, and the applicant's reference code."""
    if not _is_volunteer(submission):
        return
    fire("applications.new_application", submission)
    if submission.status == ApplicationSubmission.Status.DUPLICATE:
        return
    person = applicant(submission)
    if person and _may_send_to(person[0].email):
        fire("applications.received", submission)


def accepted(submission: ApplicationSubmission) -> None:
    """Staff accepted it: the welcome e-mail, only when the volunteer record is now approved or
    active (staff may have closed it in the volunteer module meanwhile)."""
    from apps.volunteers.models import Volunteer

    if not _is_volunteer(submission) or not submission.volunteer_id:
        return
    volunteer = Volunteer.objects.filter(id=submission.volunteer_id, is_deleted=False).first()
    if volunteer is not None and volunteer.status in WELCOMED:
        # The record as approved just now (the application's cached one is from before the decision).
        submission.volunteer = volunteer
        fire("applications.welcome", submission)


def documents_requested(submission: ApplicationSubmission) -> None:
    """Staff asked for documents: one notice per request (asking again later is a new occurrence)."""
    if _is_volunteer(submission) and submission.missing_documents_at:
        fire(
            "applications.documents_requested",
            submission,
            occurrence=f"documents:{submission.missing_documents_at.isoformat()}",
        )
