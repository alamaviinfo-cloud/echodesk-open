"""Tell staff about a new application (in-app notification).

Recipients are the form's chosen people (if they are still active members) or else
everyone holding the kind's edit permission. Only volunteer notifications carry the
applicant's name.
"""

from django.db.models import Q

from api.applications.access import permission
from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.tasks.models import Notification
from apps.tenants.models import Membership

TYPES = {
    ApplicationForm.Kind.VOLUNTEER: Notification.Type.VOLUNTEER_APPLICATION,
    ApplicationForm.Kind.BENEFICIARY: Notification.Type.BENEFICIARY_APPLICATION,
}


def active_members(charity):
    return (
        Membership.objects.filter(charity=charity, status=Membership.Status.ACTIVE)
        .select_related("user")
        .order_by("user__first_name", "user__last_name")
    )


def editors(charity, kind: str) -> list:
    """Everyone who may decide applications of `kind`: owners and holders of its edit permission."""
    held = Q(role_assignments__role__permissions__codename=permission(kind, "edit"))
    return [m.user for m in active_members(charity).filter(Q(is_owner=True) | held).distinct()]


def recipients(form: ApplicationForm) -> list:
    chosen = [str(user_id) for user_id in form.notify_user_ids or []]
    if chosen:
        users = [m.user for m in active_members(form.charity).filter(user_id__in=chosen)]
        if users:
            return users
    return editors(form.charity, form.kind)


def application_received(form: ApplicationForm, submission: ApplicationSubmission) -> None:
    from api.tasks.services import _notify

    payload = {
        "submission_id": str(submission.id),
        "form_title": submission.form_title,
        "reference_code": submission.reference_code,
        "duplicate": submission.status == ApplicationSubmission.Status.DUPLICATE,
        "name": submission.applicant_name if form.kind == ApplicationForm.Kind.VOLUNTEER else "",
    }
    _notify(form.charity_id, recipients(form), None, TYPES[form.kind], None, payload)
