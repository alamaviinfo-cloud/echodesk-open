"""Public application forms that turn into volunteer or beneficiary records.

Staff build a form of questions; each question either fills a standard field of
the record (`maps_to`, see `apps.applications.catalog`) or is a custom question
kept with the submission. People open the form through its unguessable public
token (a link or a QR code). A submission lands
as an application for staff review: it creates the record in its "not yet
reviewed" status (volunteer `applied`, beneficiary `registered`), or — when the
person is already known (same e-mail / phone / ID / name + birth date) — it is
attached to the existing record and flagged instead of creating a second one.
"""

import secrets
import uuid

from django.conf import settings
from django.db import models


def new_public_token() -> str:
    """Unguessable link token (~190 bits); also never collides with the "status" page path."""
    return secrets.token_urlsafe(24)


class ApplicationForm(models.Model):
    class Kind(models.TextChoices):
        VOLUNTEER = "volunteer", "Volunteer application"
        BENEFICIARY = "beneficiary", "Beneficiary (aid) application"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="application_forms")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=200)
    intro = models.TextField(blank=True, default="")
    thank_you_text = models.TextField(blank=True, default="")
    # Privacy notice and consent: applicants must tick it, and each submission keeps a copy of the text.
    consent_text = models.TextField()
    is_active = models.BooleanField(default=True)
    public_token = models.CharField(max_length=64, unique=True, default=new_public_token)

    # Volunteer forms only: where accepted applicants are attached (both optional).
    volunteer_role = models.ForeignKey(
        "volunteers.VolunteerRole", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    team = models.ForeignKey("teams.Team", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # Users told about new applications; empty = everyone holding the kind's edit permission.
    notify_user_ids = models.JSONField(default=list, blank=True)
    # The language the texts above are written in (tr / en / ar); `translations` holds the other two.
    language = models.CharField(max_length=8, default="en", db_default="en")
    # Other languages of the texts above: {"en": {"title", "intro", "thank_you_text", "consent_text"}, "ar": {…}}.
    # A missing language (or text) falls back to English, then to the form's own text (`translations.pick`).
    translations = models.JSONField(default=dict, blank=True, db_default={})

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["charity", "kind"])]

    def __str__(self):
        return f"{self.title} ({self.kind})"


class ApplicationFormField(models.Model):
    class Type(models.TextChoices):
        TEXT = "text", "Short text"
        LONG_TEXT = "long_text", "Long text"
        EMAIL = "email", "E-mail"
        PHONE = "phone", "Phone"
        NUMBER = "number", "Number"
        DATE = "date", "Date"
        SELECT = "select", "Single choice"
        MULTI_SELECT = "multi_select", "Multiple choice"
        YES_NO = "yes_no", "Yes / no"
        FILE = "file", "File upload"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    form = models.ForeignKey(ApplicationForm, on_delete=models.CASCADE, related_name="fields")
    sort_order = models.PositiveSmallIntegerField(default=0)
    # A standard record field this question fills ("first_name", "household_size"…); empty = custom question.
    maps_to = models.CharField(max_length=40, blank=True, default="")
    label = models.CharField(max_length=200)
    help_text = models.CharField(max_length=300, blank=True, default="")
    field_type = models.CharField(max_length=20, choices=Type.choices, default=Type.TEXT)
    options = models.JSONField(default=list, blank=True)
    required = models.BooleanField(default=False)
    # Custom questions only; standard fields follow the record's own sensitive-field rules.
    is_sensitive = models.BooleanField(default=False)
    # Other languages: {"en": {"label", "help_text", "options": [labels in the order of `options`]}, "ar": {…}}.
    # Only the labels change with the language: an answer is always one of `options` (the canonical values).
    translations = models.JSONField(default=dict, blank=True, db_default={})

    class Meta:
        ordering = ["sort_order"]

    def __str__(self):
        return self.label


class ApplicationSubmission(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        DUPLICATE = "duplicate", "Matches an existing record"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="application_submissions")
    form = models.ForeignKey(ApplicationForm, on_delete=models.SET_NULL, null=True, related_name="submissions")
    # Snapshots: editing or deleting the form never rewrites what was asked.
    kind = models.CharField(max_length=20, choices=ApplicationForm.Kind.choices)
    form_title = models.CharField(max_length=200)
    reference_code = models.CharField(max_length=16, unique=True)
    applicant_name = models.CharField(max_length=300, blank=True, default="")
    # [{field_id, label, field_type, maps_to, sensitive, value, on_record}] — see api.applications.answers.
    answers = models.JSONField(default=list)
    # [{field_id, label, file_id, name, size, mime_type}]
    files = models.JSONField(default=list, blank=True)

    # The record the application belongs to: created by it, or the existing one it matched.
    volunteer = models.ForeignKey(
        "volunteers.Volunteer", on_delete=models.SET_NULL, null=True, blank=True, related_name="applications"
    )
    beneficiary = models.ForeignKey(
        "beneficiaries.Beneficiary", on_delete=models.SET_NULL, null=True, blank=True, related_name="applications"
    )
    household = models.ForeignKey(
        "beneficiaries.BeneficiaryHousehold", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_record = models.BooleanField(default=False)
    # Why it matched an existing record: email / phone / national_id / name_birth_date.
    duplicate_reason = models.CharField(max_length=20, blank=True, default="")

    # The language the applicant used; the automatic e-mails to them follow it.
    language = models.CharField(max_length=8, blank=True, default="", db_default="")
    # Documents staff asked the applicant for (staff text, `missing-documents`); empty = none outstanding. The time
    # anchors the optional reminder (`applications.documents_reminder`).
    missing_documents = models.TextField(blank=True, default="", db_default="")
    missing_documents_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True, default="")

    # Keyed hashes (never the values) so the applicant can check the status with code + phone/e-mail.
    contact_phone_hash = models.CharField(max_length=64, blank=True, default="")
    contact_email_hash = models.CharField(max_length=64, blank=True, default="")
    # Abuse handling only: a keyed hash of the IP, never the address itself.
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")
    consent_at = models.DateTimeField()
    consent_text = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["charity", "kind", "status"]),
            models.Index(fields=["form", "created_at"]),
            # The automatic notifications' window queries ("unanswered for 7 days", the documents reminder).
            models.Index(fields=["kind", "status", "created_at"]),
            models.Index(fields=["kind", "missing_documents_at"]),
        ]

    def __str__(self):
        return f"{self.reference_code} — {self.applicant_name}"
