import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage


class BeneficiaryHousehold(models.Model):
    """A family / household served by the charity."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REGISTERED = "registered", "Registered"
        VERIFIED = "verified", "Verified"
        SERVED = "served", "Served"
        INACTIVE = "inactive", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="beneficiary_households")
    code = models.CharField(max_length=32, blank=True, default="", help_text="Per-charity code like H-2026-0001.")

    head_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=50, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    community = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Community or nationality, in the organization's own words.",
    )

    # Location
    address = models.TextField(blank=True, default="")
    district = models.CharField(max_length=120, blank=True, default="")
    city = models.CharField(max_length=120, blank=True, default="")
    country = models.CharField(max_length=120, blank=True, default="")

    family_size = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Declared family size.")
    is_refugee = models.BooleanField(default=False)
    female_headed = models.BooleanField(default=False)
    income_level = models.CharField(max_length=20, blank=True, default="", help_text="none/low/medium/high")
    shelter_type = models.CharField(
        max_length=30, blank=True, default="", help_text="rented/owned/camp/temporary/with_relatives"
    )

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REGISTERED)
    consent_given_at = models.DateTimeField(null=True, blank=True, help_text="Data-protection consent timestamp.")
    notes = models.TextField(blank=True, default="")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code or 'Household'} — {self.head_name}"


class Beneficiary(models.Model):
    """An individual beneficiary, optionally a member of a household."""

    class Gender(models.TextChoices):
        MALE = "male", "Male"
        FEMALE = "female", "Female"
        OTHER = "other", "Other"
        UNSPECIFIED = "", "Unspecified"

    class Vulnerability(models.TextChoices):
        NONE = "none", "None"
        ORPHAN = "orphan", "Orphan"
        WIDOW = "widow", "Widow"
        DISABLED = "disabled", "Disabled"
        ELDERLY = "elderly", "Elderly"
        CHRONIC = "chronic", "Chronic illness"
        SINGLE_PARENT = "single_parent", "Single parent"
        UNACCOMPANIED_MINOR = "unaccompanied_minor", "Unaccompanied minor"

    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        VERIFIED = "verified", "Verified"
        SERVED = "served", "Served"
        INACTIVE = "inactive", "Inactive"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="beneficiaries")
    household = models.ForeignKey(
        BeneficiaryHousehold, on_delete=models.SET_NULL, null=True, blank=True, related_name="members"
    )
    code = models.CharField(max_length=32, blank=True, default="", help_text="Per-charity code like B-2026-0001.")

    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150, blank=True, default="")
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=Gender.choices, blank=True, default="")
    relation = models.CharField(max_length=80, blank=True, default="", help_text="Relation to head of household.")
    is_head = models.BooleanField(default=False)
    community = models.CharField(max_length=100, blank=True, default="")
    national_id_number = models.CharField(max_length=100, blank=True, default="")
    document_type = models.CharField(
        max_length=30, blank=True, default="", help_text="national_id/passport/temp_protection/none"
    )
    phone = models.CharField(max_length=50, blank=True, default="")
    marital_status = models.CharField(
        max_length=20, blank=True, default="", help_text="single/married/widowed/divorced"
    )
    language = models.CharField(max_length=60, blank=True, default="")
    vulnerability = models.CharField(max_length=24, choices=Vulnerability.choices, default=Vulnerability.NONE)
    disability_type = models.CharField(max_length=100, blank=True, default="")

    source = models.CharField(max_length=20, default="manual", help_text="manual/import/assessment/application…")
    tags = models.JSONField(default=list, blank=True)
    consent_data_at = models.DateTimeField(null=True, blank=True)
    consent_photo_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REGISTERED)
    # "Archived" transition (no longer actively served; historical record preserved).
    leaved_at = models.DateTimeField(null=True, blank=True)
    leaved_reason = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["household"])]

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


def distribution_signature_folder(distribution) -> str:
    return f"beneficiaries/{distribution.charity_id}/signatures/"


def distribution_signature_path(distribution, filename):
    """Private storage: per organization, one random folder per file; opened only through per-viewer links
    (`api.beneficiaries.signatures`)."""
    return f"{distribution_signature_folder(distribution)}{uuid.uuid4().hex}/{filename}"


class Distribution(models.Model):
    """A record of aid given to a beneficiary/household, with an acknowledgment signature (drawn on canvas or an
    uploaded scan)."""

    class AidType(models.TextChoices):
        FOOD_PARCEL = "food_parcel", "Food parcel"
        CASH = "cash", "Cash"
        WINTER_KIT = "winter_kit", "Winter kit"
        SCHOOL_KIT = "school_kit", "School kit"
        QURBANI = "qurbani", "Qurbani meat"
        HYGIENE_KIT = "hygiene_kit", "Hygiene kit"
        MEDICAL = "medical", "Medical support"
        VOUCHER = "voucher", "Voucher"
        RENT_SUPPORT = "rent_support", "Rent support"
        SHELTER = "shelter", "Shelter"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        DISTRIBUTED = "distributed", "Distributed"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="distributions")
    beneficiary = models.ForeignKey(
        Beneficiary, on_delete=models.SET_NULL, null=True, blank=True, related_name="distributions"
    )
    household = models.ForeignKey(
        BeneficiaryHousehold, on_delete=models.SET_NULL, null=True, blank=True, related_name="distributions"
    )

    aid_type = models.CharField(max_length=20, choices=AidType.choices, default=AidType.FOOD_PARCEL)
    description = models.CharField(max_length=255, blank=True, default="")
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=1)
    unit = models.CharField(max_length=40, blank=True, default="")
    # The amount as it was given, in its own currency; never converted.
    value = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    currency = models.ForeignKey(
        "currencies.Currency", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    distributed_at = models.DateField(null=True, blank=True)
    distributed_by = models.ForeignKey(
        "tenants.Membership", on_delete=models.SET_NULL, null=True, blank=True, related_name="distributions_made"
    )
    id_verified = models.BooleanField(default=False)
    # Acknowledgment signature: a drawn-canvas PNG or an uploaded scan (image/PDF).
    signature = models.FileField(
        upload_to=distribution_signature_path, storage=private_storage, max_length=255, blank=True
    )
    signed_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DISTRIBUTED)
    notes = models.TextField(blank=True, default="")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-distributed_at", "-created_at"]
        indexes = [models.Index(fields=["beneficiary"])]

    def __str__(self):
        return f"{self.get_aid_type_display()} → {self.beneficiary or self.household}"


class BeneficiaryFeedback(models.Model):
    """Complaints & Feedback Mechanism (CFM): complaints, suggestions, appreciation,
    questions and satisfaction (PDM) — logged in-app or via a public form."""

    class Type(models.TextChoices):
        COMPLAINT = "complaint", "Complaint"
        SUGGESTION = "suggestion", "Suggestion"
        APPRECIATION = "appreciation", "Appreciation"
        QUESTION = "question", "Question"
        REQUEST = "request", "Request"
        # On a child with an orphan file (or a household with files) this opens a complaint review task on the file.
        SUPPORT_CUT = "support_cut", "Support was cut"

    class Channel(models.TextChoices):
        IN_PERSON = "in_person", "In person"
        PHONE = "phone", "Phone"
        FORM = "form", "Public form"
        EMAIL = "email", "Email"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        IN_REVIEW = "in_review", "In review"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="beneficiary_feedback")
    beneficiary = models.ForeignKey(
        Beneficiary, on_delete=models.SET_NULL, null=True, blank=True, related_name="feedback"
    )
    household = models.ForeignKey(
        BeneficiaryHousehold, on_delete=models.SET_NULL, null=True, blank=True, related_name="feedback"
    )

    type = models.CharField(max_length=16, choices=Type.choices, default=Type.SUGGESTION)
    channel = models.CharField(max_length=12, choices=Channel.choices, default=Channel.IN_PERSON)
    category = models.CharField(max_length=120, blank=True, default="")
    subject = models.CharField(max_length=255, blank=True, default="")
    message = models.TextField(blank=True, default="")
    is_sensitive = models.BooleanField(default=False)

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    assigned_to = models.ForeignKey(
        "tenants.Membership", on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_feedback"
    )
    resolution = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)
    satisfaction = models.PositiveSmallIntegerField(null=True, blank=True, help_text="1-5 (PDM).")

    contact_name = models.CharField(max_length=255, blank=True, default="")
    contact_phone = models.CharField(max_length=50, blank=True, default="")
    source = models.CharField(max_length=12, default="manual", help_text="manual/public")

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["charity", "status"])]

    def __str__(self):
        return f"{self.get_type_display()} ({self.status})"


class BeneficiaryStatusLog(models.Model):
    """Append-only audit trail of beneficiary status transitions."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.CASCADE, related_name="status_log")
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


class BeneficiaryNote(models.Model):
    """Append-only case log: field notes about a beneficiary."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.CASCADE, related_name="case_notes")
    note = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
