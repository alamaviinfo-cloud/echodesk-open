"""Staff decisions on an application: accept, merge into the matched record, reject.

- **accept** (an application that created its record): volunteer → `approved`
  through the volunteer status graph (applied → under_review → approved, each step
  logged); beneficiary → `verified` (household too). A volunteer form's team and
  role are attached.
- **merge** (an application that matched an existing record): its answers fill the
  record's *empty* fields only, the form's team and role are attached; the
  record's status is left to staff.
- **reject**: a record the application created is closed (volunteer `rejected`,
  beneficiary archived + household inactive); a matched record is left alone.
  Sensitive answers still on the application are erased.

Volunteer applications: **accept** sends the welcome (`api.applications.notices`). **reject** also erases the
answers that served only the assessment (birth date, gender, school, occupation, NGO experience;
`ASSESSMENT_ONLY`). Staff may ask the applicant for documents while it is open (`request_documents_sync`).
"""

from datetime import datetime, timezone

from django.db import transaction
from fastapi import HTTPException

from api.applications import notices, records, serialize
from api.applications.access import KindAccess
from api.applications.answers import CollectedAnswers
from api.applications.inbox import get_submission
from api.beneficiaries import services as beneficiary_services
from api.volunteers import services as volunteer_services
from apps.applications import catalog
from apps.applications.models import ApplicationForm, ApplicationSubmission
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans import shield
from apps.volunteers.models import Volunteer

Status = ApplicationSubmission.Status
APPROVAL_PATH = {
    Volunteer.Status.APPLIED: (Volunteer.Status.UNDER_REVIEW, Volunteer.Status.APPROVED),
    Volunteer.Status.UNDER_REVIEW: (Volunteer.Status.APPROVED,),
}
REVIEWABLE = (Status.NEW, Status.DUPLICATE)
# Volunteer answers that only serve deciding on the application: erased from it when it is turned down.
ASSESSMENT_ONLY = frozenset(
    {"date_of_birth", "gender"} | {f.key for f in catalog.VOLUNTEER_FIELDS if f.target == catalog.ON_APPLICATION}
)


def _locked(charity, user_access: KindAccess, submission_id) -> ApplicationSubmission:
    """Row-lock first so two people deciding at once can't both act on the application."""
    ApplicationSubmission.objects.select_for_update().filter(charity=charity, id=submission_id).values_list(
        "id"
    ).first()
    return get_submission(charity, submission_id, user_access, "edit")


def _open_for_review(submission: ApplicationSubmission, allowed: tuple) -> None:
    if submission.status not in REVIEWABLE:
        raise HTTPException(status_code=409, detail="error.applications.already_reviewed")
    if submission.status not in allowed:
        raise HTTPException(status_code=400, detail="error.applications.wrong_action")


def _collected(submission: ApplicationSubmission) -> CollectedAnswers:
    """The standard answers still on the application (sensitive ones moved to a record are gone)."""
    collected = CollectedAnswers(answers=submission.answers or [])
    for answer in collected.answers:
        if answer.get("maps_to") and answer.get("value") not in (None, "", []) and not answer.get("on_record"):
            collected.mapped[answer["maps_to"]] = answer["value"]
            collected.mapped_field_ids[answer["maps_to"]] = answer["field_id"]
    return collected


def _close(submission: ApplicationSubmission, status: str, user, note: str) -> None:
    submission.status = status
    submission.reviewed_by = user
    submission.reviewed_at = datetime.now(timezone.utc)
    submission.review_note = note.strip()
    # Decided: no document is awaited any more (the reminder's audience empties with the status too).
    submission.missing_documents, submission.missing_documents_at = "", None
    submission.save()


# ── attaching to the form's team and role ──


def _attach_volunteer(volunteer: Volunteer, form: ApplicationForm | None) -> None:
    from apps.teams.models import VolunteerTeamMembership

    if form is None:
        return
    if form.team_id:
        VolunteerTeamMembership.objects.get_or_create(team_id=form.team_id, volunteer=volunteer)
    if form.volunteer_role_id:
        volunteer.possible_roles.add(form.volunteer_role_id)


def _form(submission: ApplicationSubmission) -> ApplicationForm | None:
    if not submission.form_id:
        return None
    return ApplicationForm.objects.filter(id=submission.form_id).first()


# ── accept ──


def _approve_volunteer(volunteer: Volunteer, user, note: str) -> None:
    for step in APPROVAL_PATH.get(volunteer.status, ()):
        volunteer_services._transition_sync(volunteer.id, step, user.id, note, sees_risk=False)


def _verify_beneficiary(beneficiary: Beneficiary, user, note: str) -> None:
    if beneficiary.status == Beneficiary.Status.REGISTERED:
        beneficiary_services._transition_sync(beneficiary.charity_id, beneficiary.id, "verified", user.id, note)
    household = beneficiary.household
    if household and household.status in (BeneficiaryHousehold.Status.DRAFT, BeneficiaryHousehold.Status.REGISTERED):
        household.status = BeneficiaryHousehold.Status.VERIFIED
        household.save()


def accept_sync(charity, user, access: KindAccess, submission_id, note: str) -> dict:
    with transaction.atomic():
        submission = _locked(charity, access, submission_id)
        _open_for_review(submission, (Status.NEW,))
        if submission.volunteer_id and submission.volunteer and not submission.volunteer.is_deleted:
            _approve_volunteer(submission.volunteer, user, note)
            _attach_volunteer(Volunteer.objects.get(id=submission.volunteer_id), _form(submission))
        elif submission.beneficiary_id and submission.beneficiary and not shield.hides(submission.beneficiary):
            beneficiary = Beneficiary.objects.select_related("household").get(id=submission.beneficiary_id)
            _verify_beneficiary(beneficiary, user, note)
        else:
            raise HTTPException(status_code=409, detail="error.applications.record_missing")
        _close(submission, Status.ACCEPTED, user, note)
        notices.accepted(submission)
    return serialize.detail(get_submission(charity, submission_id, access), access)


# ── merge ──


def _mark_copied(submission: ApplicationSubmission, copied_keys: list[str]) -> None:
    for answer in submission.answers or []:
        if answer.get("maps_to") in copied_keys and answer.get("sensitive"):
            answer.update(value=None, on_record=True)


def merge_sync(charity, user, access: KindAccess, submission_id, note: str) -> dict:
    with transaction.atomic():
        submission = _locked(charity, access, submission_id)
        _open_for_review(submission, (Status.DUPLICATE,))
        collected = _collected(submission)
        if submission.volunteer_id and submission.volunteer and not submission.volunteer.is_deleted:
            volunteer = Volunteer.objects.get(id=submission.volunteer_id)
            copied = records.merge_into_volunteer(volunteer, collected)
            _attach_volunteer(volunteer, _form(submission))
        elif submission.beneficiary_id and submission.beneficiary and not shield.hides(submission.beneficiary):
            beneficiary = Beneficiary.objects.select_related("household").get(id=submission.beneficiary_id)
            copied = records.merge_into_beneficiary(beneficiary, collected)
        else:
            raise HTTPException(status_code=409, detail="error.applications.record_missing")
        _mark_copied(submission, copied)
        _close(submission, Status.ACCEPTED, user, note)
    return serialize.detail(get_submission(charity, submission_id, access), access)


# ── reject ──


def _close_created_record(submission: ApplicationSubmission, user, note: str) -> None:
    volunteer, beneficiary = submission.volunteer, submission.beneficiary
    if volunteer and volunteer.status in APPROVAL_PATH:
        volunteer_services._transition_sync(volunteer.id, Volunteer.Status.REJECTED, user.id, note, sees_risk=False)
        _forget_assessment_data(volunteer.id)
    # A child with an orphan file is the orphan module's: a rejected application leaves its record alone.
    if beneficiary and not shield.hides(beneficiary) and beneficiary.status == Beneficiary.Status.REGISTERED:
        beneficiary_services._transition_sync(beneficiary.charity_id, beneficiary.id, "archived", user.id, note)
        household = submission.household
        if household and household.status == BeneficiaryHousehold.Status.REGISTERED:
            household.status = BeneficiaryHousehold.Status.INACTIVE
            household.save()


def _forget_assessment_data(volunteer_id) -> None:
    """A volunteer record an application made and the decision turned down keeps no birth date or gender: they served
    the assessment only, and the form's notice says so. The change history keeps neither (`apps/history/registry.py`)."""
    volunteer = Volunteer.objects.select_for_update().get(id=volunteer_id)
    volunteer.date_of_birth, volunteer.gender = None, ""
    volunteer.dob_verified_at, volunteer.dob_verified_by = None, None
    volunteer.save(update_fields=["date_of_birth", "gender", "dob_verified_at", "dob_verified_by", "updated_at"])


def _erase_sensitive(submission: ApplicationSubmission) -> None:
    assessment_only = ASSESSMENT_ONLY if submission.kind == ApplicationForm.Kind.VOLUNTEER else frozenset()
    for answer in submission.answers or []:
        if answer.get("on_record"):
            continue
        if answer.get("sensitive") or answer.get("maps_to") in assessment_only:
            answer["value"] = None


def reject_sync(charity, user, access: KindAccess, submission_id, note: str) -> dict:
    with transaction.atomic():
        submission = _locked(charity, access, submission_id)
        _open_for_review(submission, REVIEWABLE)
        if submission.created_record:
            _close_created_record(submission, user, note)
        _erase_sensitive(submission)
        _close(submission, Status.REJECTED, user, note)
    return serialize.detail(get_submission(charity, submission_id, access), access)


# ── documents ──


def request_documents_sync(charity, user, access: KindAccess, submission_id, text: str) -> dict:
    """Ask the applicant of an open volunteer application for documents (staff text, sent as written), or clear the
    request (empty text: they arrived). Each new request e-mails the applicant; the optional reminder counts from
    it. Plain-text staff input; no file is taken here."""
    text = (text or "").strip()
    with transaction.atomic():
        submission = _locked(charity, access, submission_id)
        if submission.kind != ApplicationForm.Kind.VOLUNTEER:
            raise HTTPException(status_code=400, detail="error.applications.wrong_action")
        if submission.status not in REVIEWABLE:
            raise HTTPException(status_code=409, detail="error.applications.already_reviewed")
        changed = text != submission.missing_documents
        submission.missing_documents = text
        if changed:
            submission.missing_documents_at = datetime.now(timezone.utc) if text else None
        submission.save(update_fields=["missing_documents", "missing_documents_at", "updated_at"])
        if text and changed:
            notices.documents_requested(submission)
    return serialize.detail(get_submission(charity, submission_id, access), access)
