"""Household needs assessment: rounds with their own code prefix (`HHA-001`), versioned assessments of a household
(each visit or correction is a new row, older ones stay), the members roster linked to `Beneficiary` rows, and the
table import's batches. It attaches only to `BeneficiaryHousehold` and `Beneficiary`.

Which field is normal, sensitive or special-category lives in `apps/assessments/sensitive.py`."""

import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage


class AssessmentRound(models.Model):
    """A data collection round: its prefix and sequence give the assessment codes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="assessment_rounds")
    name = models.CharField(max_length=200)
    code_prefix = models.CharField(max_length=10, help_text="Upper-case letters/digits, e.g. HHA.")
    # The last number handed out (codes are never reused, even after a delete). Out of the change history's undo
    # (`quiet`): an undo never moves it back; the next number also stays above every number in use.
    last_number = models.PositiveIntegerField(default=0)
    country = models.CharField(max_length=120, blank=True, default="")
    region = models.CharField(max_length=120, blank=True, default="")
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, default="active")
    description = models.TextField(blank=True, default="")
    # {need filter key: target number} — the round's goal per need.
    targets = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["charity", "code_prefix"], name="assessment_round_prefix_unique"),
        ]

    def __str__(self):
        return f"{self.code_prefix} — {self.name}"


def signature_path(assessment, filename):
    return f"assessments/{assessment.charity_id}/signatures/{uuid.uuid4().hex}/{filename}"


class HouseholdAssessment(models.Model):
    """One version of a household's assessment. A new visit or a correction is a new row (`version` + 1,
    `previous` = the row it replaced); only the newest row of a household has `is_latest`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="household_assessments")
    # PROTECT: versions are append-only, so a household with assessments is never deleted under them (its delete
    # answers 409, an undo of its creation is refused); delete the versions first.
    household = models.ForeignKey(
        "beneficiaries.BeneficiaryHousehold", on_delete=models.PROTECT, related_name="assessments"
    )
    round = models.ForeignKey(AssessmentRound, on_delete=models.PROTECT, related_name="assessments")
    # `HHA-001`: the household's code in the round; corrections in the same round keep it (version tells them apart).
    code = models.CharField(max_length=24)
    number = models.PositiveIntegerField()
    version = models.PositiveIntegerField(default=1)
    previous = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    is_latest = models.BooleanField(default=True)
    source = models.CharField(max_length=10, default="office")
    # Idempotency of a phone submission (unique per organization): a retry returns the first row.
    client_uuid = models.UUIDField(null=True, blank=True)
    # The code the record had in a spreadsheet or another system.
    legacy_code = models.CharField(max_length=100, blank=True, default="")
    # Ids of this organization's households a household made by this save may be (same phone, or same head in the
    # same community, but not both head and phone): the office checks them.
    possible_duplicate_ids = models.JSONField(default=list, blank=True)

    # ── Visit ──
    visit_date = models.DateField(null=True, blank=True)
    country = models.CharField(max_length=120, blank=True, default="")
    city = models.CharField(max_length=120, blank=True, default="")
    region = models.CharField(max_length=120, blank=True, default="")
    collector = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    collector_name = models.CharField(max_length=200, blank=True, default="")
    interview_place = models.CharField(max_length=10, blank=True, default="")
    interview_place_other = models.CharField(max_length=200, blank=True, default="")
    consent_given = models.BooleanField(default=False)
    consent_by = models.CharField(max_length=20, blank=True, default="")
    consent_language = models.CharField(max_length=10, blank=True, default="")
    consent_text_version = models.CharField(max_length=40, blank=True, default="")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_accuracy = models.FloatField(null=True, blank=True)
    consent_signature = models.FileField(upload_to=signature_path, storage=private_storage, max_length=255, blank=True)

    # ── Head of household ──
    # Not "head_name": the history labels a row by its first label field, and this one is sensitive.
    head_full_name = models.CharField(max_length=255, blank=True, default="")
    head_gender = models.CharField(max_length=10, blank=True, default="")
    head_birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    head_marital_status = models.CharField(max_length=20, blank=True, default="")
    head_relation_to_children = models.CharField(max_length=20, blank=True, default="")

    # ── Adult education ──
    mother_education = models.CharField(max_length=20, blank=True, default="")
    father_education = models.CharField(max_length=20, blank=True, default="")
    literacy = models.CharField(max_length=10, blank=True, default="")
    languages = models.JSONField(default=list, blank=True)

    # ── Composition ──
    total_members = models.PositiveSmallIntegerField(null=True, blank=True)
    adults = models.PositiveSmallIntegerField(null=True, blank=True)
    children_under_18 = models.PositiveSmallIntegerField(null=True, blank=True)
    elderly_over_60 = models.PositiveSmallIntegerField(null=True, blank=True)
    pregnant_or_lactating = models.PositiveSmallIntegerField(null=True, blank=True)
    members_with_disability = models.PositiveSmallIntegerField(null=True, blank=True)
    school_age_out_of_school = models.PositiveSmallIntegerField(null=True, blank=True)

    # ── Migration (special category) ──
    origin_country = models.CharField(max_length=120, blank=True, default="")
    origin_region = models.CharField(max_length=120, blank=True, default="")
    left_origin_on = models.DateField(null=True, blank=True)
    arrived_on = models.DateField(null=True, blank=True)

    # ── Legal status (special category; optional, may be "prefer_not_to_say") ──
    legal_status = models.CharField(max_length=40, blank=True, default="")
    document_type = models.CharField(max_length=30, blank=True, default="")
    document_number = models.CharField(max_length=60, blank=True, default="")

    # ── Support network ──
    has_support_nearby = models.CharField(max_length=10, blank=True, default="")
    support_from = models.JSONField(default=list, blank=True)
    support_note = models.CharField(max_length=500, blank=True, default="")

    # ── Income ──
    income_sources = models.JSONField(default=list, blank=True)
    working_members = models.PositiveSmallIntegerField(null=True, blank=True)
    monthly_income_band = models.CharField(max_length=20, blank=True, default="")
    has_debt = models.CharField(max_length=10, blank=True, default="")

    # ── Other aid received ──
    other_aid = models.JSONField(default=list, blank=True)
    other_aid_note = models.TextField(blank=True, default="")

    # ── Housing ──
    housing_type = models.CharField(max_length=20, blank=True, default="")
    monthly_rent = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    rooms = models.PositiveSmallIntegerField(null=True, blank=True)
    heating = models.CharField(max_length=20, blank=True, default="")
    housing_problems = models.JSONField(default=list, blank=True)

    # ── Food ──
    meal_skipping = models.CharField(max_length=10, blank=True, default="")
    food_access = models.CharField(max_length=15, blank=True, default="")

    # ── Health (special category; disability by function, Washington Group short set) ──
    chronic_illness = models.CharField(max_length=10, blank=True, default="")
    healthcare_access = models.CharField(max_length=10, blank=True, default="")
    regular_medication = models.CharField(max_length=10, blank=True, default="")
    wg_seeing = models.CharField(max_length=24, blank=True, default="")
    wg_hearing = models.CharField(max_length=24, blank=True, default="")
    wg_walking = models.CharField(max_length=24, blank=True, default="")
    wg_remembering = models.CharField(max_length=24, blank=True, default="")
    wg_self_care = models.CharField(max_length=24, blank=True, default="")
    wg_communicating = models.CharField(max_length=24, blank=True, default="")

    # ── Assessor ──
    observation = models.TextField(blank=True, default="")
    interventions = models.JSONField(default=list, blank=True)
    mother_needs = models.JSONField(default=list, blank=True)
    mother_vocational_field = models.CharField(max_length=200, blank=True, default="")
    father_needs = models.JSONField(default=list, blank=True)
    father_vocational_field = models.CharField(max_length=200, blank=True, default="")
    # Only a flag for the protection track: never details on this form.
    protection_concern = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["charity", "code", "version"], name="assessment_code_version_unique"),
            models.UniqueConstraint(fields=["household", "version"], name="assessment_household_version_unique"),
            models.UniqueConstraint(
                fields=["household"], condition=models.Q(is_latest=True), name="assessment_household_one_latest"
            ),
            models.UniqueConstraint(
                fields=["charity", "client_uuid"],
                condition=models.Q(client_uuid__isnull=False),
                name="assessment_client_uuid_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["charity", "is_latest"]),
            models.Index(fields=["round", "number"]),
        ]

    def __str__(self):
        return f"{self.code} v{self.version}"


class AssessmentMember(models.Model):
    """One person on an assessment's roster. Linked to (or, when nobody matches, made into) a `Beneficiary` of the
    household; a possible duplicate (`match_status=review`) or a row of a new version that may be the earlier person or
    another one (`unclear`) waits for a person's decision."""

    class Match(models.TextChoices):
        LINKED = "linked", "Linked to an existing person"
        CREATED = "created", "Created"
        REVIEW = "review", "Possible duplicate, waiting"
        UNCLEAR = "unclear", "Unclear who it is, waiting"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment = models.ForeignKey(HouseholdAssessment, on_delete=models.CASCADE, related_name="members")
    beneficiary = models.ForeignKey(
        "beneficiaries.Beneficiary", on_delete=models.SET_NULL, null=True, blank=True, related_name="assessment_rows"
    )
    position = models.PositiveSmallIntegerField(default=0)
    # Not first_name/last_name: the history would label the row with them, and the roster is sensitive.
    given_name = models.CharField(max_length=150)
    family_name = models.CharField(max_length=150, blank=True, default="")
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=10, blank=True, default="")
    relation = models.CharField(max_length=20, blank=True, default="")
    school_work = models.CharField(max_length=20, blank=True, default="")
    # Empowerment needs of a youth, same keys as mother_needs.
    needs = models.JSONField(default=list, blank=True)
    vocational_field = models.CharField(max_length=200, blank=True, default="")
    match_status = models.CharField(max_length=10, choices=Match.choices, default=Match.CREATED)
    # People the row may be: those a decision waits on and, whatever the status, a child with an orphan file the saver
    # may not see (shown only to people who may, `api/assessments/roster.py`).
    candidate_ids = models.JSONField(default=list, blank=True)
    # The person the row was linked to, once they left the register or the household. An id alone, nothing about them.
    former_id = models.UUIDField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["position"]
        indexes = [models.Index(fields=["beneficiary"])]

    @property
    def full_name(self):
        return f"{self.given_name} {self.family_name}".strip()


class AssessmentImport(models.Model):
    """One committed table import: what it created, so it can be rolled back (households, people, assessments)."""

    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        PARTIAL = "partial", "Completed with errors"
        ROLLED_BACK = "rolled_back", "Rolled back"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="assessment_imports")
    round = models.ForeignKey(AssessmentRound, on_delete=models.SET_NULL, null=True, related_name="imports")
    file_name = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COMPLETED)
    households_created = models.JSONField(default=list, blank=True)
    beneficiaries_created = models.JSONField(default=list, blank=True)
    assessments_created = models.JSONField(default=list, blank=True)
    row_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    # The change-history request the commit wrote under: changes of its records from any other request are later
    # work, which blocks the rollback.
    request_id = models.UUIDField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    rolled_back_at = models.DateTimeField(null=True, blank=True)
    rolled_back_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]


class AssessmentAccessLog(models.Model):
    """Content-free, append-only log of special-category reads and sensitive exports."""

    class Action(models.TextChoices):
        VIEW_SPECIAL = "view_special", "Opened special-category fields"
        REVEAL_DOCUMENT = "reveal_document", "Revealed the document number"
        EXPORT_SENSITIVE = "export_sensitive", "Exported with sensitive columns"
        FILTER_PROTECTION = "filter_protection", "Listed or exported by the protection flag"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    action = models.CharField(max_length=20, choices=Action.choices)
    assessment = models.ForeignKey(
        HouseholdAssessment, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Plain values (no FK): the row still names the record after the version, or the import, is deleted.
    household_id = models.UUIDField(null=True, blank=True)
    code = models.CharField(max_length=24, blank=True, default="")
    # The special-category groups opened or exported ("identity", "health", "protection"), never their values.
    groups = models.JSONField(default=list, blank=True)
    row_count = models.PositiveIntegerField(default=0)
    reason = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["charity", "created_at"])]
