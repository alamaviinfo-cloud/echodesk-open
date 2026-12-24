import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage

# A volunteer's papers (ID and passport copies, background checks, CVs, certificates) live on the private
# storage, per organization, one random folder per file (no guessable or clashing names), and open only through
# per-viewer links (`api.volunteers.files`). The photo is an avatar: public storage, but under a random folder too.


def volunteer_document_folder(document) -> str:
    return f"volunteers/{document.volunteer.charity_id}/documents/"


def volunteer_document_path(document, filename):
    return f"{volunteer_document_folder(document)}{uuid.uuid4().hex}/{filename}"


def volunteer_certification_folder(certification) -> str:
    return f"volunteers/{certification.volunteer.charity_id}/certifications/"


def volunteer_certification_path(certification, filename):
    return f"{volunteer_certification_folder(certification)}{uuid.uuid4().hex}/{filename}"


VOLUNTEER_PHOTO_FOLDER = "volunteers/photos/"


def volunteer_photo_path(volunteer, filename):
    return f"{VOLUNTEER_PHOTO_FOLDER}{uuid.uuid4().hex}/{filename}"


class Volunteer(models.Model):
    """A volunteer record. Charity-scoped, created by internal staff."""

    class Status(models.TextChoices):
        APPLIED = "applied", "Applied"
        UNDER_REVIEW = "under_review", "Under Review"
        APPROVED = "approved", "Approved"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        REJECTED = "rejected", "Rejected"
        RISK = "risk", "Risk"
        LEAVED = "leaved", "Leaved"

    class VolunteerType(models.TextChoices):
        CONTINUOUS = "continuous", "Continuous (30-day threshold)"
        PROJECT_BASED = "project_based", "Project-based"
        SEASONAL = "seasonal", "Seasonal (12-month threshold)"
        EVENT_BASED = "event_based", "Event-based"

    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        OTHER = "other", "Other"
        PREFER_NOT_TO_SAY = "prefer_not_to_say", "Prefer not to say"

    class AvailabilityFrequency(models.TextChoices):
        FLEXIBLE = "flexible", "Flexible"
        WEEKDAYS = "weekdays", "Weekdays only"
        WEEKENDS = "weekends", "Weekends only"
        EVENINGS = "evenings", "Evenings only"
        ONE_TIME = "one_time", "One-time"
        EVENT_BASED = "event_based", "Event-based"

    class BackgroundCheckStatus(models.TextChoices):
        NOT_REQUIRED = "not_required", "Not required"
        PENDING = "pending", "Pending"
        CLEARED = "cleared", "Cleared"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="volunteers",
    )
    code = models.CharField(
        max_length=32,
        help_text="Per-charity human-readable identifier like V-2026-0001.",
    )

    # ── Identity ──
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=50, blank=True, default="")
    photo = models.ImageField(upload_to=volunteer_photo_path, max_length=255, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    # Set only through `apps.volunteers.minors.verify_date_of_birth` (staff with `volunteers.verify_dob`, from an ID).
    # Someone counts as an adult only while these are set; changing the date clears them (`save`).
    dob_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    dob_verified_at = models.DateTimeField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=Gender.choices, blank=True, default="")
    nationality = models.CharField(max_length=100, blank=True, default="")
    national_id_number = models.CharField(max_length=100, blank=True, default="")

    # ── Address ──
    address_line1 = models.CharField(max_length=255, blank=True, default="")
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state = models.CharField(max_length=100, blank=True, default="")
    postcode = models.CharField(max_length=20, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")

    # ── Emergency contact ──
    emergency_contact_name = models.CharField(max_length=255, blank=True, default="")
    emergency_contact_relation = models.CharField(max_length=100, blank=True, default="")
    emergency_contact_phone = models.CharField(max_length=50, blank=True, default="")
    emergency_contact_email = models.EmailField(blank=True, default="")

    # ── Availability (top-level summary; detailed slots live on VolunteerAvailabilitySlot) ──
    availability_frequency = models.CharField(
        max_length=20,
        choices=AvailabilityFrequency.choices,
        blank=True,
        default="",
    )
    hours_per_week_min = models.PositiveSmallIntegerField(null=True, blank=True)
    hours_per_week_max = models.PositiveSmallIntegerField(null=True, blank=True)
    willing_to_travel = models.BooleanField(default=False)
    travel_radius_km = models.PositiveIntegerField(null=True, blank=True)
    earliest_start_date = models.DateField(null=True, blank=True)
    commitment_months = models.PositiveSmallIntegerField(null=True, blank=True)

    # ── Health & accessibility (all optional, sensitive) ──
    allergies = models.TextField(blank=True, default="")
    medical_conditions = models.TextField(blank=True, default="")
    accessibility_needs = models.TextField(blank=True, default="")
    dietary_restrictions = models.TextField(blank=True, default="")

    # ── Background check ──
    background_check_status = models.CharField(
        max_length=20,
        choices=BackgroundCheckStatus.choices,
        default=BackgroundCheckStatus.NOT_REQUIRED,
    )
    background_check_consent_at = models.DateTimeField(null=True, blank=True)

    # ── Motivation / interests ──
    motivation = models.TextField(blank=True, default="")
    previous_experience = models.TextField(blank=True, default="")
    interests = models.JSONField(
        default=list,
        blank=True,
        help_text="Free-form tags: project types, age groups, cause areas.",
    )
    # Catalog roles this volunteer is eligible to fill — managed by coordinators.
    possible_roles = models.ManyToManyField(
        "volunteers.VolunteerRole",
        blank=True,
        related_name="volunteers",
    )
    notes_internal = models.TextField(
        blank=True,
        default="",
        help_text="Staff-only notes; not shown to the volunteer.",
    )

    class ConsentChannel(models.TextChoices):
        IN_PERSON = "in_person", "In person"
        PAPER = "paper", "Signed paper form"
        ONLINE_FORM = "online_form", "Online form"
        EMAIL = "email", "E-mail"
        PHONE = "phone", "Phone"
        OTHER = "other", "Other"

    # How staff obtained the consents below: consent must be provable.
    consent_channel = models.CharField(max_length=20, choices=ConsentChannel.choices, blank=True)

    # ── Agreements (timestamp present = consented) ──
    agreed_code_of_conduct_at = models.DateTimeField(null=True, blank=True)
    agreed_data_privacy_at = models.DateTimeField(null=True, blank=True)
    agreed_photo_release_at = models.DateTimeField(null=True, blank=True)
    agreed_terms_at = models.DateTimeField(null=True, blank=True)

    # ── Volunteer type (drives activity threshold) ──
    volunteer_type = models.CharField(
        max_length=20,
        choices=VolunteerType.choices,
        default=VolunteerType.CONTINUOUS,
        help_text="Determines the inactivity threshold for active/inactive transitions.",
    )

    # ── Status pipeline ──
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPLIED)
    applied_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    interviewed_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    # Activity tracking — drives auto active/inactive/risk transitions.
    last_activity_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the volunteer last completed a task. Drives auto status.",
    )
    # "Leaved" transition (volunteer has departed; historical record preserved).
    leaved_at = models.DateTimeField(null=True, blank=True)
    leaved_reason = models.TextField(blank=True, default="")

    # ── Metadata ──
    is_deleted = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_volunteers",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = (("charity", "email"), ("charity", "code"))
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["charity", "status"]),
            models.Index(fields=["charity", "is_deleted"]),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.code})"

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        # Only a date read from the database counts (not one loaded later from a deferred field).
        if "date_of_birth" in instance.__dict__:
            instance._stored_date_of_birth = instance.date_of_birth
        return instance

    def save(self, *args, **kwargs):
        # Whatever path changes the date (edit, import, undo, admin), a verification of the old date
        # must not vouch for the new one.
        loaded = {"date_of_birth", "dob_verified_at"} <= self.__dict__.keys() and hasattr(self, "_stored_date_of_birth")
        if loaded and self.dob_verified_at is not None and self.date_of_birth != self._stored_date_of_birth:
            self.dob_verified_at = None
            self.dob_verified_by = None
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = {*update_fields, "dob_verified_at", "dob_verified_by"}
        super().save(*args, **kwargs)
        if "date_of_birth" in self.__dict__:
            self._stored_date_of_birth = self.date_of_birth

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class VolunteerRole(models.Model):
    """Charity-scoped catalog of roles a volunteer may be eligible for
    (e.g. Driver, Translator, Photographer). Many-to-many with Volunteer
    via Volunteer.possible_roles."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey(
        "tenants.Charity",
        on_delete=models.CASCADE,
        related_name="volunteer_roles",
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=80)
    description = models.TextField(blank=True, default="")
    icon = models.CharField(max_length=50, blank=True, default="")
    color = models.CharField(max_length=20, blank=True, default="slate")
    is_system = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("charity", "slug")
        ordering = ["sort_order", "name"]

    def __str__(self):
        return f"{self.name} ({self.charity.slug})"


class VolunteerSkill(models.Model):
    class Proficiency(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        EXPERT = "expert", "Expert"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="skills")
    name = models.CharField(max_length=150)
    proficiency = models.CharField(
        max_length=20,
        choices=Proficiency.choices,
        default=Proficiency.BEGINNER,
    )
    years_experience = models.PositiveSmallIntegerField(null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "created_at"]


class VolunteerLanguage(models.Model):
    class Proficiency(models.TextChoices):
        BASIC = "basic", "Basic"
        CONVERSATIONAL = "conversational", "Conversational"
        FLUENT = "fluent", "Fluent"
        NATIVE = "native", "Native"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="languages")
    language = models.CharField(max_length=100)
    proficiency = models.CharField(
        max_length=20,
        choices=Proficiency.choices,
        default=Proficiency.CONVERSATIONAL,
    )
    can_read = models.BooleanField(default=True)
    can_write = models.BooleanField(default=True)
    can_speak = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "created_at"]


class VolunteerCertification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="certifications")
    name = models.CharField(max_length=255)
    issuing_organization = models.CharField(max_length=255, blank=True, default="")
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    document = models.FileField(
        upload_to=volunteer_certification_path, storage=private_storage, max_length=255, blank=True
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "created_at"]


class VolunteerAvailabilitySlot(models.Model):
    class DayOfWeek(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="availability_slots")
    day_of_week = models.PositiveSmallIntegerField(choices=DayOfWeek.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["day_of_week", "start_time"]


class VolunteerReference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="references")
    name = models.CharField(max_length=255)
    relation = models.CharField(max_length=100, blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    years_known = models.PositiveSmallIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "created_at"]


class VolunteerDocument(models.Model):
    class Category(models.TextChoices):
        RESUME = "resume", "Resume / CV"
        ID_COPY = "id_copy", "ID / Passport copy"
        BACKGROUND_CHECK = "background_check", "Background check report"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="documents")
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.OTHER)
    file = models.FileField(upload_to=volunteer_document_path, storage=private_storage, max_length=255)
    description = models.CharField(max_length=255, blank=True, default="")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "uploaded_at"]


class VolunteerStatusLog(models.Model):
    """Append-only audit trail of status transitions."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name="status_log")
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-changed_at"]
