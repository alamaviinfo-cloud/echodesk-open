"""The orphan file: a coded, protected file per child, one-to-one with the child's `Beneficiary` and tied to the
household (`BeneficiaryHousehold`).

Identity and health live in their own tables (`OrphanIdentity`, `OrphanHealth`) so no serializer reads them by
accident; they open only with `orphans.identity` / `orphans.health`. None of these models is in the generic change
history (`apps.history`): a manager's `history.view_all` must not open a child's file. The file keeps its own
change book (`OrphanChange`, never values of identity or health), care history and status log.
"""

import uuid

from django.conf import settings
from django.db import models

from apps.files.models import private_storage

from . import choices as c


class OrphanSettings(models.Model):
    """One organization's rules for the programme. `next_file_number` is the file-number counter: the row is locked
    while a number is handed out, and a number is never handed out twice."""

    charity = models.OneToOneField(
        "tenants.Charity", on_delete=models.CASCADE, primary_key=True, related_name="orphan_settings"
    )
    accepted_classes = models.JSONField(default=list, blank=True)
    intake_min_age = models.PositiveSmallIntegerField(default=0)
    intake_max_age = models.PositiveSmallIntegerField(default=14)
    exit_age = models.PositiveSmallIntegerField(default=18)
    # The child leaves at the end of the school year in which they reach `exit_age`.
    exit_at_school_year_end = models.BooleanField(default=True)
    school_year_end_month = models.PositiveSmallIntegerField(default=6)
    school_year_end_day = models.PositiveSmallIntegerField(default=30)
    # The fiqh class (father deceased, below this age) is shown with `fiqh_note`; empty = not computed.
    fiqh_age_limit = models.PositiveSmallIntegerField(null=True, blank=True)
    fiqh_note = models.CharField(max_length=300, blank=True, default="This is not a religious ruling.")
    file_prefix = models.CharField(max_length=6, default="CF")
    visit_interval_months = models.PositiveSmallIntegerField(default=6)
    # The priority score: {criterion key: weight 0–100} of the five built-in criteria
    # (`apps.orphans.scoring.CRITERIA`); a key left out keeps its default weight, 0 turns the criterion off.
    score_weights = models.JSONField(default=dict, blank=True)
    # Waiting time adds to the score: points per full month waited, up to a cap.
    waiting_points_per_month = models.PositiveSmallIntegerField(default=2)
    waiting_points_max = models.PositiveSmallIntegerField(default=20)
    # The yearly household reassessment: due this long after the household's latest assessment.
    reassessment_interval_months = models.PositiveSmallIntegerField(default=12)
    next_file_number = models.PositiveIntegerField(default=1)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)


class OrphanImport(models.Model):
    """One table import: what it created, so it can be rolled back."""

    class State(models.TextChoices):
        DONE = "done", "Done"
        ROLLED_BACK = "rolled_back", "Rolled back"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    file_name = models.CharField(max_length=255, blank=True, default="")
    total = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    # Update mode (`on_existing: update`): files that already existed and got new values from the sheet.
    updated_count = models.PositiveIntegerField(default=0)
    unchanged_count = models.PositiveIntegerField(default=0)
    updated_files = models.JSONField(default=list, blank=True)
    # False once an update wrote a value the books keep only as "changed" (identity): it cannot be put back.
    restorable = models.BooleanField(default=True)
    # Ids the batch created, in creation order: files, children (Beneficiary), households.
    created_beneficiaries = models.JSONField(default=list, blank=True)
    created_households = models.JSONField(default=list, blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DONE)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    rolled_back_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    rolled_back_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class OrphanFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="orphan_files")
    # RESTRICT: deleting the child's beneficiary row alone (its own route, an undo, an import revert) must never wipe
    # a file of any status with its identity, health, consents and documents — the file goes first, on purpose. An
    # organization's deletion still takes both (the file is reached through `charity` too).
    child = models.OneToOneField("beneficiaries.Beneficiary", on_delete=models.RESTRICT, related_name="orphan_file")
    household = models.ForeignKey(
        "beneficiaries.BeneficiaryHousehold", on_delete=models.RESTRICT, related_name="orphan_files"
    )

    # ── codes ──
    file_number = models.CharField(max_length=20)
    legacy_code = models.CharField(max_length=64, blank=True, default="")

    # ── identity additions (the rest is on the Beneficiary; the protected part in OrphanIdentity) ──
    birth_date_estimated = models.BooleanField(default=False)
    mother_tongue = models.CharField(max_length=60, blank=True, default="")
    languages = models.JSONField(default=list, blank=True)

    # ── orphanhood: father and mother apart ──
    father_name = models.CharField(max_length=200, blank=True, default="")
    father_status = models.CharField(max_length=12, choices=c.ParentStatus.choices, default=c.ParentStatus.UNKNOWN)
    father_status_date = models.DateField(null=True, blank=True)
    # Only the year is known (an old list says "2015"): kept as the year, never a made-up 1 January. Set only while
    # the date is empty.
    father_status_year = models.PositiveSmallIntegerField(null=True, blank=True)
    father_cause = models.CharField(max_length=12, choices=c.LossCause.choices, blank=True, default="")
    father_evidence = models.CharField(max_length=24, choices=c.Evidence.choices, blank=True, default="")
    father_verification = models.CharField(
        max_length=12, choices=c.Verification.choices, default=c.Verification.UNVERIFIED
    )
    mother_name = models.CharField(max_length=200, blank=True, default="")
    mother_status = models.CharField(max_length=12, choices=c.ParentStatus.choices, default=c.ParentStatus.UNKNOWN)
    mother_status_date = models.DateField(null=True, blank=True)
    mother_status_year = models.PositiveSmallIntegerField(null=True, blank=True)
    mother_cause = models.CharField(max_length=12, choices=c.LossCause.choices, blank=True, default="")
    mother_evidence = models.CharField(max_length=24, choices=c.Evidence.choices, blank=True, default="")
    mother_verification = models.CharField(
        max_length=12, choices=c.Verification.choices, default=c.Verification.UNVERIFIED
    )
    # Computed from the two statuses on every save (apps.orphans.classify), stored to filter on.
    orphan_class = models.CharField(max_length=16, choices=c.OrphanClass.choices, default=c.OrphanClass.NONE)

    # ── care (changes go to OrphanCareChange) ──
    lives_with = models.CharField(max_length=16, choices=c.LivesWith.choices, blank=True, default="")
    caregiver_name = models.CharField(max_length=200, blank=True, default="")
    caregiver_relation = models.CharField(max_length=80, blank=True, default="")
    caregiver_birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    caregiver_phone = models.CharField(max_length=50, blank=True, default="")
    caregiver_work = models.CharField(max_length=16, choices=c.Work.choices, blank=True, default="")
    legal_representative = models.CharField(
        max_length=20, choices=c.LegalRepresentative.choices, blank=True, default=""
    )

    # ── education ──
    attends_school = models.BooleanField(null=True, blank=True)
    not_attending_reason = models.CharField(max_length=12, choices=c.NotAttendingReason.choices, blank=True, default="")
    school_type = models.CharField(max_length=12, choices=c.SchoolType.choices, blank=True, default="")
    grade = models.CharField(max_length=30, blank=True, default="")
    attendance = models.CharField(max_length=10, choices=c.Attendance.choices, blank=True, default="")
    performance = models.CharField(max_length=8, choices=c.Performance.choices, blank=True, default="")
    extra_courses = models.CharField(max_length=300, blank=True, default="")
    school_costs = models.CharField(max_length=300, blank=True, default="")
    teacher_note = models.TextField(blank=True, default="")

    # ── personal ──
    hobbies = models.CharField(max_length=300, blank=True, default="")
    favourite_subjects = models.CharField(max_length=300, blank=True, default="")
    dream = models.CharField(max_length=300, blank=True, default="")
    talents = models.CharField(max_length=300, blank=True, default="")
    own_words = models.TextField(blank=True, default="")

    # ── programme (the status moves only through `apps.orphans.workflow`) ──
    status = models.CharField(max_length=20, choices=c.ProgramStatus.choices, default=c.ProgramStatus.CANDIDATE)
    status_reason = models.CharField(max_length=32, blank=True, default="")
    status_note = models.CharField(max_length=500, blank=True, default="")
    status_changed_at = models.DateTimeField(null=True, blank=True)
    intake_date = models.DateField(null=True, blank=True)
    responsible_worker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    next_visit_date = models.DateField(null=True, blank=True)
    planned_exit_date = models.DateField(null=True, blank=True)
    planned_exit_route = models.CharField(max_length=16, choices=c.ExitRoute.choices, blank=True, default="")

    # ── waiting list: an accepted child whose support has not started yet; the day it joined, empty = not on it ──
    waiting_since = models.DateField(null=True, blank=True)

    # ── where the list came from (kept on the file: a later import does not take it away) ──
    source_partner = models.CharField(max_length=200, blank=True, default="")
    source_period = models.CharField(max_length=100, blank=True, default="")

    import_batch = models.ForeignKey(
        OrphanImport, on_delete=models.SET_NULL, null=True, blank=True, related_name="files"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # The create screen's key for one "Kaydet": the same key sent again (a retried request, a second tap) answers the
    # file it made, never a second one (api/orphans/files.py `_repeat_of`).
    client_uuid = models.UUIDField(null=True, blank=True, editable=False)
    # The organization's own fields (`OrphanCustomField`, target `file`): {key: value}, validated against
    # the definition on every write (`apps.orphans.custom_fields`). A retired field's value stays here, unshown.
    custom_values = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["file_number"]
        constraints = [
            models.UniqueConstraint(fields=["charity", "file_number"], name="orphan_file_number_unique"),
            models.UniqueConstraint(
                fields=["charity", "client_uuid"],
                condition=models.Q(client_uuid__isnull=False),
                name="orphan_file_client_uuid_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["charity", "status"]),
            models.Index(fields=["charity", "orphan_class"]),
            models.Index(fields=["charity", "waiting_since"]),
            models.Index(fields=["household"]),
        ]

    def __str__(self):
        # Never the child's name: this string lands in logs and admin lists.
        return self.file_number


class OrphanIdentity(models.Model):
    """Identity fields (`orphans.identity`, step-up, every read in the access log)."""

    orphan = models.OneToOneField(OrphanFile, on_delete=models.CASCADE, primary_key=True, related_name="identity")
    name_native = models.CharField(max_length=200, blank=True, default="")
    birthplace = models.CharField(max_length=200, blank=True, default="")
    nationality = models.CharField(max_length=100, blank=True, default="")
    id_document_type = models.CharField(max_length=40, blank=True, default="")
    # Normalized (no spaces, upper case).
    id_number = models.CharField(max_length=40, blank=True, default="")
    school_name = models.CharField(max_length=200, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["id_number"])]


class OrphanHealth(models.Model):
    """Special-category health data (`orphans.health`; every read in the access log)."""

    orphan = models.OneToOneField(OrphanFile, on_delete=models.CASCADE, primary_key=True, related_name="health")
    general_health = models.CharField(max_length=8, choices=c.GeneralHealth.choices, blank=True, default="")
    chronic_illness = models.CharField(max_length=300, blank=True, default="")
    # {domain: level} over choices.FUNCTION_DOMAINS × FUNCTION_LEVELS.
    functioning = models.JSONField(default=dict, blank=True)
    height_cm = models.PositiveSmallIntegerField(null=True, blank=True)
    weight_kg = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    vaccination = models.CharField(max_length=12, choices=c.Vaccination.choices, blank=True, default="")
    medication = models.CharField(max_length=300, blank=True, default="")
    last_checkup = models.DateField(null=True, blank=True)
    psychosocial_note = models.TextField(blank=True, default="")
    referrals = models.TextField(blank=True, default="")
    # The primary caregiver's health (special-category data of an adult): with the child's, behind `orphans.health`.
    caregiver_health = models.CharField(max_length=300, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)


class OrphanCareChange(models.Model):
    """The care arrangement before and after one change (who the child lives with, caregiver, legal representative)."""

    id = models.BigAutoField(primary_key=True)
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="care_changes")
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.CharField(max_length=300, blank=True, default="")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-id"]


class OrphanStatusLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="status_log")
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status = models.CharField(max_length=20)
    reason = models.CharField(max_length=32, blank=True, default="")
    note = models.CharField(max_length=500, blank=True, default="")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-id"]


class OrphanChange(models.Model):
    """The file's own change book: `fields` = [{field, before, after}] for programme-level fields, and
    [{field, hidden: true}] for identity and health (their values are never kept)."""

    class Source(models.TextChoices):
        MANUAL = "manual", "Manual"
        IMPORT = "import", "Import"

    id = models.BigAutoField(primary_key=True)
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="changes")
    action = models.CharField(max_length=24)
    fields = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.MANUAL)
    # The update batch that wrote this change (its rollback puts the `before` values back).
    import_batch = models.ForeignKey(
        OrphanImport, on_delete=models.SET_NULL, null=True, blank=True, related_name="changes"
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at", "-id"]


def _orphan_file_path(instance, filename):
    """Private storage, per organization, one random folder per file (the name never carries the child's)."""
    extension = filename.rsplit(".", 1)[-1].lower()[:8] if "." in filename else "bin"
    return f"orphans/{instance.orphan.charity_id}/{uuid.uuid4().hex}/{uuid.uuid4().hex}.{extension}"


class OrphanConsent(models.Model):
    """One consent by purpose. In force while not withdrawn, not past `valid_until`, not refused
    by the child (any age) and — from the 12+ band — assented to by the child (`checklist.consent_in_force`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="consents")
    purpose = models.CharField(max_length=20, choices=c.ConsentPurpose.choices)
    given_by_type = models.CharField(max_length=20, choices=c.LegalRepresentative.choices)
    given_by_name = models.CharField(max_length=200, blank=True, default="")
    child_assent = models.CharField(max_length=10, choices=c.ChildAssent.choices, default=c.ChildAssent.NOT_ASKED)
    # The age band at recording (choices.ASSENT_BANDS), kept: the child grows older, the record does not change.
    child_age_band = models.CharField(max_length=8, blank=True, default="")
    method = models.CharField(max_length=16, choices=c.ConsentMethod.choices)
    witness_name = models.CharField(max_length=200, blank=True, default="")
    language = models.CharField(max_length=20, blank=True, default="")
    text_version = models.CharField(max_length=40, blank=True, default="")
    given_on = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    withdrawal_reason = models.CharField(max_length=300, blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["purpose", "-given_on", "-created_at"]
        indexes = [models.Index(fields=["orphan", "purpose"])]


class OrphanDocument(models.Model):
    """One row per document type of a file (the checklist). The bytes are on the private storage and open only for
    `orphans.identity` holders after step-up, one access-log row per open."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="documents")
    doc_type = models.CharField(max_length=24, choices=c.DocumentType.choices)
    present = models.BooleanField(default=False)
    issued_on = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    file = models.FileField(
        storage=private_storage, upload_to=_orphan_file_path, blank=True, default="", max_length=255
    )
    content_type = models.CharField(max_length=100, blank=True, default="")
    note = models.CharField(max_length=500, blank=True, default="")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["orphan", "doc_type"], name="orphan_document_once")]


class OrphanMedia(models.Model):
    """The ID photo (for the file only) and images that do not show the face (drawing, hands, from behind, from afar).
    Images are re-encoded by the upload pipeline (EXIF and location removed). No face recognition of any kind."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="media")
    kind = models.CharField(max_length=12, choices=c.MediaKind.choices)
    file = models.FileField(
        storage=private_storage, upload_to=_orphan_file_path, blank=True, default="", max_length=255
    )
    content_type = models.CharField(max_length=100, blank=True, default="")
    captured_on = models.DateField(null=True, blank=True)
    consent = models.ForeignKey(OrphanConsent, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    expires_on = models.DateField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["kind", "-created_at"]


class OrphanAccessLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("OrphanAccessLog rows are never updated")

    def delete(self):
        raise PermissionError("OrphanAccessLog rows are never deleted")

    def bulk_update(self, *args, **kwargs):
        raise PermissionError("OrphanAccessLog rows are never updated")


class OrphanAccessLog(models.Model):
    """Who opened which protected part of which file, when (ids and codes only). Append-only."""

    class Action(models.TextChoices):
        IDENTITY = "identity", "Identity fields"
        HEALTH = "health", "Health fields"
        DOCUMENT = "document", "Document file"
        EXPORT_IDENTITY = "export_identity", "Export with identity fields"
        ID_LOOKUP = "id_lookup", "Duplicate lookup by ID number"
        # A file opened, a list export, and the section's own lock events (`apps.orphans.stepup`).
        VIEW = "view", "File viewed"
        EXPORT = "export", "List export"
        STEP_UP = "step_up", "Unlocked"
        STEP_UP_FAILED = "step_up_failed", "Failed unlock attempt"
        LOCK = "lock", "Kilitlendi"

    objects = OrphanAccessLogQuerySet.as_manager()

    id = models.BigAutoField(primary_key=True)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    # Kept as a plain id too: the row outlives the file.
    orphan = models.ForeignKey(OrphanFile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    orphan_ref = models.UUIDField(null=True, blank=True)
    file_number = models.CharField(max_length=20, blank=True, default="")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    user_ref = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=16, choices=Action.choices)
    # A document type, an export's reason code, a row count: never a value of the file.
    detail = models.CharField(max_length=300, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at", "-id"]
        indexes = [models.Index(fields=["charity", "at"]), models.Index(fields=["orphan_ref", "at"])]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("OrphanAccessLog rows are never updated")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("OrphanAccessLog rows are never deleted")


class OrphanStepUp(models.Model):
    """The orphan section unlocked for one person, in one organization, on one sign-in (`session_ref`: the
    refresh-token family the access token names; never empty). `expires_at` slides with every request
    (`apps.orphans.stepup`)."""

    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    session_ref = models.CharField(max_length=36)
    method = models.CharField(max_length=12)
    verified_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "charity", "session_ref"], name="orphan_stepup_once_per_session")
        ]


# ── intake workflow, priority score, visits, tasks, needs plan ──


class OrphanDecision(models.Model):
    """A four-eyes decision on a file. `prepared_by` submitted the file for decision
    or proposed the change; `decided_by` is someone else holding `orphans.decide` (never the preparer, owners
    included). One pending decision per file. The file's status changes only when a decision is approved
    (`apps.orphans.workflow`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="decisions")
    kind = models.CharField(max_length=20, choices=c.DecisionKind.choices)
    from_status = models.CharField(max_length=20)
    # The proposal's target (accept_or_reject: chosen by the decider, active or not_eligible).
    to_status = models.CharField(max_length=20, blank=True, default="")
    # A code (`choices.STATUS_REASONS`) where the status has a list, plus free text.
    reason = models.CharField(max_length=32, blank=True, default="")
    note = models.CharField(max_length=1000, blank=True, default="")
    # Accept: the file goes on the waiting list (default yes).
    join_waiting_list = models.BooleanField(default=True)
    # What the preparer saw when submitting ("no household assessment", "age out of the intake range"...): codes only.
    warnings = models.JSONField(default=list, blank=True)
    outcome = models.CharField(max_length=12, choices=c.DecisionOutcome.choices, default=c.DecisionOutcome.PENDING)
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    prepared_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=1000, blank=True, default="")
    # Suspension: decided within three months.
    decide_by = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-prepared_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["orphan"], condition=models.Q(outcome="pending"), name="orphan_decision_one_pending"
            ),
        ]
        indexes = [models.Index(fields=["charity", "outcome"])]


class OrphanScore(models.Model):
    """The file's priority score: a ranking suggestion, never a decision. `base` is the five weighted
    criteria; waiting points are added when read (`scoring.total`). No household assessment → `scored` false and no
    number (the score never guesses). The wellbeing form is never an input."""

    orphan = models.OneToOneField(OrphanFile, on_delete=models.CASCADE, primary_key=True, related_name="score")
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    scored = models.BooleanField(default=False)
    base = models.PositiveSmallIntegerField(null=True, blank=True)
    # {"criteria": [{key, weight, points, raw, max, answers: [{source, field, level, value, points}]}], "missing": …}
    explanation = models.JSONField(default=dict, blank=True)
    assessment = models.ForeignKey(
        "assessments.HouseholdAssessment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    computed_at = models.DateTimeField(auto_now=True)


class OrphanVisit(models.Model):
    """A home visit: the intake visit, the six-monthly presence and status visit, the yearly household
    reassessment (linked to the assessment version, never a copy of its form). "Could not be made" is a record
    with a coded reason and does not move the next visit date. `client_uuid` makes a phone's offline replay
    idempotent (one per organization)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="visits")
    kind = models.CharField(max_length=14, choices=c.VisitKind.choices)
    outcome = models.CharField(max_length=14, choices=c.VisitOutcome.choices, default=c.VisitOutcome.DONE)
    not_possible_reason = models.CharField(
        max_length=16, choices=c.VisitNotPossibleReason.choices, blank=True, default=""
    )
    visit_date = models.DateField()
    visited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    child_seen = models.BooleanField(null=True, blank=True)
    same_address = models.BooleanField(null=True, blank=True)
    same_caregiver = models.BooleanField(null=True, blank=True)
    school_attendance = models.CharField(max_length=16, choices=c.VisitSchool.choices, blank=True, default="")
    health_status = models.CharField(max_length=8, choices=c.VisitHealth.choices, blank=True, default="")
    support_received = models.CharField(max_length=8, choices=c.SupportReceived.choices, blank=True, default="")
    new_needs = models.CharField(max_length=500, blank=True, default="")
    note = models.TextField(blank=True, default="")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    gps_accuracy = models.FloatField(null=True, blank=True)
    # The household reassessment this visit is (an assessment version).
    assessment = models.ForeignKey(
        "assessments.HouseholdAssessment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    client_uuid = models.UUIDField(null=True, blank=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-visit_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["charity", "client_uuid"],
                condition=models.Q(client_uuid__isnull=False),
                name="orphan_visit_client_uuid_unique",
            ),
            models.UniqueConstraint(
                fields=["orphan", "assessment"],
                condition=models.Q(assessment__isnull=False),
                name="orphan_visit_assessment_once",
            ),
        ]
        indexes = [models.Index(fields=["charity", "visit_date"]), models.Index(fields=["orphan", "kind"])]


class OrphanWellbeing(models.Model):
    """The optional wellbeing form (six areas, 1–4). A 1 opens an urgent task. Never wired into the priority score
    (`apps.orphans.scoring` does not read it)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="wellbeing")
    visit = models.ForeignKey(OrphanVisit, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    assessed_on = models.DateField()
    nutrition = models.PositiveSmallIntegerField()
    shelter_care = models.PositiveSmallIntegerField()
    protection = models.PositiveSmallIntegerField()
    health = models.PositiveSmallIntegerField()
    psychosocial = models.PositiveSmallIntegerField()
    education = models.PositiveSmallIntegerField()
    note = models.CharField(max_length=1000, blank=True, default="")
    client_uuid = models.UUIDField(null=True, blank=True, editable=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-assessed_on", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["charity", "client_uuid"],
                condition=models.Q(client_uuid__isnull=False),
                name="orphan_wellbeing_client_uuid_unique",
            ),
        ]


class OrphanTask(models.Model):
    """The module's own work items (a child never lands in the general task module): the three-month suspension
    decision, a household reassessment (mother remarried), an urgent wellbeing follow-up, a complaint review."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    orphan = models.ForeignKey(OrphanFile, on_delete=models.CASCADE, related_name="tasks")
    kind = models.CharField(max_length=20, choices=c.TaskKind.choices)
    # Why it was opened, as a code ("mother_remarried", "wellbeing", "feedback"), never a value of the file.
    source = models.CharField(max_length=24, blank=True, default="")
    decision = models.ForeignKey(OrphanDecision, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    wellbeing = models.ForeignKey(OrphanWellbeing, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    feedback = models.ForeignKey(
        "beneficiaries.BeneficiaryFeedback", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    note = models.CharField(max_length=500, blank=True, default="")
    due_on = models.DateField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    status = models.CharField(max_length=10, choices=c.TaskStatus.choices, default=c.TaskStatus.OPEN)
    outcome_note = models.CharField(max_length=1000, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["due_on", "-created_at"]
        indexes = [models.Index(fields=["charity", "status", "due_on"]), models.Index(fields=["orphan", "kind"])]


class OrphanGoal(models.Model):
    """The needs plan: a goal of the household, optionally for one child, with a referral to another organization;
    reviewed every three months."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    household = models.ForeignKey(
        "beneficiaries.BeneficiaryHousehold", on_delete=models.CASCADE, related_name="orphan_goals"
    )
    orphan = models.ForeignKey(OrphanFile, on_delete=models.SET_NULL, null=True, blank=True, related_name="goals")
    area = models.CharField(max_length=14, choices=c.GoalArea.choices)
    goal = models.CharField(max_length=500)
    responsible = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    due_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=14, choices=c.GoalStatus.choices, default=c.GoalStatus.PLANNED)
    referral_note = models.CharField(max_length=300, blank=True, default="")
    outcome = models.CharField(max_length=1000, blank=True, default="")
    next_review_on = models.DateField(null=True, blank=True)
    last_reviewed_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["status", "due_on", "-created_at"]
        indexes = [models.Index(fields=["charity", "next_review_on"]), models.Index(fields=["household"])]


# ── the sealed protection track ──
#
# Only `orphans.protection` reads or writes these. They never appear in the file's tabs, lists, exports (the owner
# export too), notification texts, `OrphanChange`, the generic history (not Tracked) or search. Recorded
# without the family's consent (child-protection practice). Its own access log: `OrphanAccessLog` is read by
# `orphans.settings` holders and would tell them a record exists.


class ProtectionConcern(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    # SET_NULL, never RESTRICT: a sealed record must not block anyone else's delete or rollback (a refusal would tell
    # them it exists). Deleting the household or the file detaches the record; the officer keeps it through the
    # snapshots below, set whenever the link is set. Rollback and delete checks skip this detach
    # (`apps.orphans.shield.blocks_when_detached`).
    household = models.ForeignKey(
        "beneficiaries.BeneficiaryHousehold", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    orphan = models.ForeignKey(OrphanFile, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    household_code = models.CharField(max_length=32, blank=True, default="")
    orphan_file_number = models.CharField(max_length=20, blank=True, default="")
    source = models.CharField(max_length=12, choices=c.ConcernSource.choices, default=c.ConcernSource.MANUAL)
    source_assessment = models.ForeignKey(
        "assessments.HouseholdAssessment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    concern_type = models.CharField(max_length=18, choices=c.ConcernType.choices, blank=True, default="")
    risk_level = models.CharField(max_length=10, choices=c.RiskLevel.choices, blank=True, default="")
    status = models.CharField(max_length=8, choices=c.ConcernStatus.choices, default=c.ConcernStatus.DRAFT)
    observed = models.TextField(blank=True, default="")
    actions_taken = models.TextField(blank=True, default="")
    # Mandatory before closing: reported to the child-protection ministry yes / no, and why.
    reported_to_ministry = models.BooleanField(null=True, blank=True)
    ministry_report_reason = models.CharField(max_length=1000, blank=True, default="")
    reported_on = models.DateField(null=True, blank=True)
    next_follow_up_on = models.DateField(null=True, blank=True)
    closing_note = models.CharField(max_length=1000, blank=True, default="")
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    opened_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["charity", "status"]), models.Index(fields=["household"])]

    def __str__(self):
        return f"concern {self.pk}"


class ProtectionFollowUp(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    concern = models.ForeignKey(ProtectionConcern, on_delete=models.CASCADE, related_name="follow_ups")
    happened_on = models.DateField()
    note = models.TextField(blank=True, default="")
    next_follow_up_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-happened_on", "-created_at"]


class ProtectionAccessLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("ProtectionAccessLog rows are never updated")

    def delete(self):
        raise PermissionError("ProtectionAccessLog rows are never deleted")

    def bulk_update(self, *args, **kwargs):
        raise PermissionError("ProtectionAccessLog rows are never updated")


class ProtectionAccessLog(models.Model):
    """Who listed, opened or changed which protection record, when (ids only). Append-only; read only by
    `orphans.protection` holders."""

    class Action(models.TextChoices):
        LIST = "list", "Listeledi"
        VIEW = "view", "Opened"
        CREATE = "create", "Created"
        UPDATE = "update", "Changed"
        FOLLOW_UP = "follow_up", "Takip ekledi"
        CLOSE = "close", "Closed"
        REOPEN = "reopen", "Reopened"

    objects = ProtectionAccessLogQuerySet.as_manager()

    id = models.BigAutoField(primary_key=True)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    concern = models.ForeignKey(ProtectionConcern, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    concern_ref = models.UUIDField(null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    user_ref = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=10, choices=Action.choices)
    # A row count, never a value of the record.
    detail = models.CharField(max_length=100, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at", "-id"]
        indexes = [models.Index(fields=["charity", "at"])]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("ProtectionAccessLog rows are never updated")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("ProtectionAccessLog rows are never deleted")


class OrphanCustomField(models.Model):
    """A field the organization defines for the orphan file or the household, because every organization keeps its
    lists differently. Values live on the record as JSON (`OrphanFile.custom_values`, `OrphanHouseholdValues.values`).
    The key never changes once made; the label, order, section and options may. Retired = hidden everywhere, its values
    kept; a field with values is never deleted. A sensitive field is read and written only with `orphans.identity` and
    is "changed" without values in the book, like the identity fields."""

    class Target(models.TextChoices):
        FILE = "file", "Orphan file"
        HOUSEHOLD = "household", "Household"

    class Type(models.TextChoices):
        TEXT = "text", "Short text"
        LONG_TEXT = "long_text", "Long text"
        NUMBER = "number", "Number"
        DATE = "date", "Date"
        SELECT = "select", "Single choice"
        MULTI_SELECT = "multi_select", "Multiple choice"
        YES_NO = "yes_no", "Yes / no"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    target = models.CharField(max_length=10, choices=Target.choices, default=Target.FILE)
    key = models.CharField(max_length=40)
    label = models.CharField(max_length=120)
    field_type = models.CharField(max_length=16, choices=Type.choices, default=Type.TEXT)
    options = models.JSONField(default=list, blank=True)
    required = models.BooleanField(default=False)
    sensitive = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)
    # Where the file screen shows it ("Ek bilgiler" when empty): a free heading the organization picks.
    section = models.CharField(max_length=60, blank=True, default="")
    help_text = models.CharField(max_length=300, blank=True, default="")
    retired_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["target", "sort_order", "label"]
        constraints = [models.UniqueConstraint(fields=["charity", "key"], name="orphan_custom_field_key_unique")]

    def __str__(self):
        return self.key


class OrphanHouseholdValues(models.Model):
    """The household's values for the organization's household fields (target `household`), kept in the
    orphan module so the beneficiaries module never carries orphan-programme data."""

    household = models.OneToOneField(
        "beneficiaries.BeneficiaryHousehold", on_delete=models.CASCADE, primary_key=True, related_name="orphan_values"
    )
    charity = models.ForeignKey("tenants.Charity", on_delete=models.CASCADE, related_name="+")
    values = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
