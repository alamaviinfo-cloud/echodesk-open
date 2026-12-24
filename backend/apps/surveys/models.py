"""Surveys: needs assessments in the field, satisfaction and post-distribution monitoring, staff surveys and public
surveys through a link.

A `Survey` holds the settings and the distribution; its questions live in immutable-once-answered
`SurveyVersion`s (a JSON definition of sections and questions, `api.surveys.definition`). Editing a version that
already has responses creates the next version, so every `SurveyResponse` keeps the questions it was given.
Responses are append-only: a device that sends the same `client_uuid` again gets the first row back.
Answers to sensitive questions (every free-text question, and those the builder marks) live apart
(`sensitive_answers`) and are shown only with `surveys.view_sensitive`; photos and signatures are `SurveyMedia` rows on
the private storage.
"""

import secrets
import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage


def new_public_token() -> str:
    """Unguessable link token (~190 bits)."""
    return secrets.token_urlsafe(24)


def media_path(media, filename):
    """Private storage, one folder per organization and survey, one random folder per file."""
    return f"surveys/{media.charity_id}/{media.survey_id}/{uuid.uuid4().hex}/{filename}"


class Survey(models.Model):
    class Purpose(models.TextChoices):
        NEEDS_ASSESSMENT = "needs_assessment", "Needs assessment"
        SATISFACTION = "satisfaction", "Beneficiary satisfaction"
        PDM = "pdm", "Post-distribution monitoring"
        INTERNAL = "internal", "Staff survey"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="surveys")
    # Texts are {"tr": …, "en": …, "ar": …}; the default language is always filled.
    title = models.JSONField(default=dict)
    description = models.JSONField(default=dict, blank=True)
    thank_you = models.JSONField(default=dict, blank=True)
    # Privacy notice and consent for the public link; each public response keeps a copy of the text it accepted.
    consent_text = models.JSONField(default=dict, blank=True)
    purpose = models.CharField(max_length=20, choices=Purpose.choices, default=Purpose.OTHER)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    languages = models.JSONField(default=list)
    default_language = models.CharField(max_length=5, default="en")

    # Distribution modes (any combination).
    internal_enabled = models.BooleanField(default=False)
    # Internal audience: staff holding one of these roles or in one of these teams; both empty = all staff.
    audience_role_ids = models.JSONField(default=list, blank=True)
    audience_team_ids = models.JSONField(default=list, blank=True)
    field_enabled = models.BooleanField(default=False)
    public_enabled = models.BooleanField(default=False)
    public_token = models.CharField(max_length=64, unique=True, default=new_public_token)
    # Internal + public: who answered is not stored (one-per-person then keeps a keyed hash only).
    anonymous = models.BooleanField(default=False)
    one_response_per_person = models.BooleanField(default=False)
    # Field: enumerators may link a response to a beneficiary / household.
    link_beneficiary = models.BooleanField(default=False)

    opens_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    # When it was last closed: field responses filled offline before that moment are still taken.
    closed_at = models.DateTimeField(null=True, blank=True)
    # Responses older than this many days are deleted by `surveys_tick`; null = kept until deleted.
    retention_days = models.PositiveIntegerField(null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["charity", "status"])]

    def __str__(self):
        return str((self.title or {}).get(self.default_language) or self.id)


class SurveyVersion(models.Model):
    """The questions of a survey as they were asked. Never changed once a response points at it."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    definition = models.JSONField(default=dict)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["survey", "number"], name="survey_version_number_unique")]

    def __str__(self):
        return f"{self.survey_id} v{self.number}"


class SurveyCollector(models.Model):
    """An enumerator assigned to collect a survey's field responses."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="collectors")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["survey", "user"], name="survey_collector_unique")]

    def __str__(self):
        return f"{self.survey_id} → {self.user_id}"


class SurveyResponse(models.Model):
    class Channel(models.TextChoices):
        INTERNAL = "internal", "Internal (staff answering)"
        FIELD = "field", "Field collection"
        PUBLIC = "public", "Public link"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="survey_responses")
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="responses")
    version = models.ForeignKey(SurveyVersion, on_delete=models.CASCADE, related_name="responses")
    channel = models.CharField(max_length=10, choices=Channel.choices)
    language = models.CharField(max_length=5, default="en")
    # {question key: value} of the visible, answered questions; sensitive ones only in `sensitive_answers`.
    answers = models.JSONField(default=dict, blank=True)
    sensitive_answers = models.JSONField(default=dict, blank=True)

    # Internal: the staff member who answered (empty when the survey is anonymous). Field: the enumerator.
    respondent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    collector = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    beneficiary = models.ForeignKey(
        "beneficiaries.Beneficiary", on_delete=models.SET_NULL, null=True, blank=True, related_name="survey_responses"
    )
    household = models.ForeignKey(
        "beneficiaries.BeneficiaryHousehold",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="survey_responses",
    )
    location_label = models.CharField(max_length=120, blank=True, default="")
    # The first GPS answer, kept for filters and maps.
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    # The device's idempotency key: one row per key and organization, whatever the retries.
    client_uuid = models.UUIDField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    # The device's clock when it was filled (offline responses arrive later); received_at is ours.
    submitted_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)

    # One-per-person without storing who: a keyed hash of the person (anonymous internal) or the device key (public).
    respondent_key_hash = models.CharField(max_length=64, blank=True, default="")
    consent_at = models.DateTimeField(null=True, blank=True)
    consent_text = models.TextField(blank=True, default="")
    # Abuse handling only (public): a keyed hash of the IP, never the address itself.
    ip_hash = models.CharField(max_length=64, blank=True, default="")
    user_agent = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["survey", "submitted_at"]),
            models.Index(fields=["charity", "received_at"]),
            models.Index(fields=["survey", "respondent_key_hash"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["charity", "client_uuid"],
                condition=models.Q(client_uuid__isnull=False),
                name="survey_response_client_uuid_unique",
            )
        ]

    def __str__(self):
        return f"{self.survey_id} · {self.submitted_at:%Y-%m-%d}"


class SurveyMedia(models.Model):
    """A photo or signature answer. Uploaded before its response (offline sync sends media first) and attached
    when the response arrives; never-attached uploads go after a week (`surveys_tick`)."""

    class Kind(models.TextChoices):
        PHOTO = "photo", "Photo"
        SIGNATURE = "signature", "Signature"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="survey_media")
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="media")
    response = models.ForeignKey(SurveyResponse, on_delete=models.CASCADE, null=True, blank=True, related_name="media")
    question_key = models.CharField(max_length=40)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    file = models.FileField(upload_to=media_path, storage=private_storage, max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField(default=0)
    is_sensitive = models.BooleanField(default=False)
    client_media_id = models.UUIDField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["charity", "uploaded_by", "client_media_id"], name="survey_media_client_id_unique"
            )
        ]

    def __str__(self):
        return f"{self.kind} {self.question_key}"


class DevicePreference(models.Model):
    """Whether a person collects on a device they share with others. The app then keeps no survey or answer on it.
    No row means the device is their own."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    shared_device = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["charity", "user"], name="survey_device_preference_unique")]

    def __str__(self):
        return f"{self.user_id}: {'shared' if self.shared_device else 'own'}"
