"""The coded lists of the orphan file. Keys are the API contract with the screens (translated by
key), so they are stable English words."""

from django.db import models


class ProgramStatus(models.TextChoices):
    CANDIDATE = "candidate", "Candidate"
    IN_VERIFICATION = "in_verification", "In verification"
    AWAITING_DECISION = "awaiting_decision", "Awaiting decision"
    NOT_ELIGIBLE = "not_eligible", "Not eligible"
    ACTIVE = "active", "Active"
    SUSPENDED = "suspended", "Suspended"
    EXITED = "exited", "Exited"


# The reason codes a status carries; `apps.orphans.workflow` decides the transitions.
STATUS_REASONS: dict[str, tuple[str, ...]] = {
    ProgramStatus.NOT_ELIGIBLE: (
        "class_not_accepted",
        "age_out_of_range",
        "need_not_established",
        "documents_missing",
        "duplicate",
        "other",
    ),
    ProgramStatus.SUSPENDED: ("unreachable", "document_expired", "under_review", "other"),
    ProgramStatus.EXITED: (
        # planned
        "age_limit",
        "scholarship_transfer",
        "self_sufficient",
        "transfer_other_org",
        # unplanned
        "child_died",
        "moved",
        "unreachable_3m",
        "left_school",
        "mother_remarried_no_need",
        "child_married",
        "family_request",
        "consent_withdrawn",
        "misuse",
        "supported_elsewhere",
        "duplicate_record",
        "wrong_record",
    ),
}


class ParentStatus(models.TextChoices):
    ALIVE = "alive", "Alive"
    DECEASED = "deceased", "Deceased"
    MISSING = "missing", "Missing"
    DETAINED = "detained", "Detained"
    ABANDONED = "abandoned", "Abandoned"
    UNKNOWN = "unknown", "Unknown"


class LossCause(models.TextChoices):
    ILLNESS = "illness", "Illness"
    ACCIDENT = "accident", "Accident"
    WAR = "war", "War / conflict"
    DISASTER = "disaster", "Disaster"
    OTHER = "other", "Other"
    UNKNOWN = "unknown", "Unknown"


class Evidence(models.TextChoices):
    DOCUMENT = "document", "Official document"
    CAREGIVER_DECLARATION = "caregiver_declaration", "Signed declaration of the caregiver"
    WITNESSES = "witnesses", "Witness statement"
    PARTNER_CONFIRMATION = "partner_confirmation", "Partner confirmation"
    HOME_VISIT = "home_visit", "Home visit observation"
    NONE = "none", "No evidence"


class Verification(models.TextChoices):
    UNVERIFIED = "unverified", "Unverified"
    PENDING = "pending", "In verification"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Not accepted"


class OrphanClass(models.TextChoices):
    """The computed class; an organization chooses which of them it takes in."""

    PATERNAL = "paternal", "Father deceased"
    MATERNAL = "maternal", "Mother deceased"
    DOUBLE = "double", "Both parents deceased"
    FATHER_MISSING = "father_missing", "Father missing or detained"
    BOTH_MISSING = "both_missing", "Both parents missing"
    ABANDONED = "abandoned", "Abandoned by the father"
    NONE = "none", "No class"


ALL_CLASSES = tuple(c for c in OrphanClass.values if c != OrphanClass.NONE)


class LivesWith(models.TextChoices):
    MOTHER = "mother", "Mother"
    FATHER = "father", "Father"
    GRANDPARENT = "grandparent", "Grandparent"
    UNCLE_AUNT = "uncle_aunt", "Uncle / aunt"
    SIBLING = "sibling", "Older sibling"
    OTHER_RELATIVE = "other_relative", "Other relative"
    NON_RELATIVE = "non_relative", "Non-relative"
    INSTITUTION = "institution", "Institution"


class LegalRepresentative(models.TextChoices):
    CUSTODIAL_PARENT = "custodial_parent", "Parent with custody"
    COURT_GUARDIAN = "court_guardian", "Court-appointed guardian"
    DE_FACTO_CAREGIVER = "de_facto_caregiver", "De facto caregiver"


class Work(models.TextChoices):
    REGULAR = "regular", "Regular job"
    DAILY = "daily", "Day labour"
    SELF_EMPLOYED = "self_employed", "Self-employed"
    UNEMPLOYED = "unemployed", "Not working"
    HOMEMAKER = "homemaker", "Homemaker"
    RETIRED = "retired", "Retired"
    OTHER = "other", "Other"


class SchoolType(models.TextChoices):
    PRESCHOOL = "preschool", "Preschool"
    PRIMARY = "primary", "Primary school"
    MIDDLE = "middle", "Middle school"
    HIGH = "high", "High school"
    VOCATIONAL = "vocational", "Vocational high school"
    RELIGIOUS = "religious", "Religious education"
    UNIVERSITY = "university", "University"
    OTHER = "other", "Other"


class NotAttendingReason(models.TextChoices):
    TOO_YOUNG = "too_young", "Not of school age"
    COST = "cost", "Cost"
    WORK = "work", "Working"
    DISTANCE = "distance", "Distance"
    DOCUMENTS = "documents", "Document / registration problem"
    DISABILITY = "disability", "Disability"
    LANGUAGE = "language", "Language"
    OTHER = "other", "Other"


class Attendance(models.TextChoices):
    REGULAR = "regular", "Regular"
    IRREGULAR = "irregular", "Irregular"
    RARE = "rare", "Rarely"


class Performance(models.TextChoices):
    ABOVE = "above", "Above average"
    AVERAGE = "average", "Average"
    BELOW = "below", "Below average"


class ExitRoute(models.TextChoices):
    AGE_LIMIT = "age_limit", "Age limit and end of the school year"
    SCHOLARSHIP = "scholarship", "Transfer to a scholarship programme"
    SELF_SUFFICIENT = "self_sufficient", "Family became self-sufficient"
    OTHER = "other", "Other"


class GeneralHealth(models.TextChoices):
    GOOD = "good", "Good"
    FAIR = "fair", "Fair"
    POOR = "poor", "Poor"


class Vaccination(models.TextChoices):
    COMPLETE = "complete", "Complete"
    INCOMPLETE = "incomplete", "Incomplete"
    UNKNOWN = "unknown", "Unknown"


# Washington Group short set: asked by function, never by diagnosis.
FUNCTION_DOMAINS = ("seeing", "hearing", "walking", "remembering", "self_care", "communicating")
FUNCTION_LEVELS = ("no_difficulty", "some", "a_lot", "cannot")


class DocumentType(models.TextChoices):
    DEATH_CERTIFICATE = "death_certificate", "Death certificate"
    BIRTH_CERTIFICATE = "birth_certificate", "Birth certificate or identity document"
    GUARDIANSHIP = "guardianship", "Guardianship document"
    CAREGIVER_ID = "caregiver_id", "Caregiver's identity document"
    STUDENT_CERTIFICATE = "student_certificate", "Student certificate"
    REPORT_CARD = "report_card", "Report card"
    HEALTH_REPORT = "health_report", "Health report"
    INCOME_PROOF = "income_proof", "Proof of income or rent"
    BANK_ACCOUNT = "bank_account", "Bank account details"


class MediaKind(models.TextChoices):
    ID_PHOTO = "id_photo", "ID photo (for the file only)"
    DRAWING = "drawing", "Drawing"
    HANDS = "hands", "Hands"
    FROM_BEHIND = "from_behind", "From behind"
    FROM_AFAR = "from_afar", "From afar"


# Images that do not show the child's face.
FACELESS_KINDS = frozenset({MediaKind.DRAWING, MediaKind.HANDS, MediaKind.FROM_BEHIND, MediaKind.FROM_AFAR})


class ConsentPurpose(models.TextChoices):
    REGISTRATION = "registration", "Registration and support"
    IMAGE_USE = "image_use", "Use of images"
    TRANSFER_ABROAD = "transfer_abroad", "Transfer abroad"


class ConsentMethod(models.TextChoices):
    SIGNATURE = "signature", "Signature"
    THUMBPRINT = "thumbprint", "Thumbprint"
    VERBAL_WITNESS = "verbal_witness", "Verbal + witness"


class ChildAssent(models.TextChoices):
    GIVEN = "given", "Child agreed"
    REFUSED = "refused", "Child refused"
    INFORMED = "informed", "Informed in an age-appropriate way"
    NOT_ASKED = "not_asked", "Not asked"


# The child's own say by age, next to the legal representative's consent.
ASSENT_BANDS = (("under_7", 0, 6), ("7_11", 7, 11), ("12_plus", 12, 200))
# From this band up the child's own assent is asked; a refusal is recorded and the consent does not hold.
ASSENT_REQUIRED_FROM = "12_plus"


# ── intake workflow, visits, tasks, needs plan, protection ──


class DecisionKind(models.TextChoices):
    """What an `OrphanDecision` is about. `accept_or_reject` is the file a worker submitted for decision; the others
    are proposals someone makes and another person (`orphans.decide`) approves."""

    ACCEPT_OR_REJECT = "accept_or_reject", "Acceptance or rejection"
    SUSPEND = "suspend", "Suspension"
    REINSTATE = "reinstate", "Reinstatement"
    EXIT = "exit", "Exit"
    READMIT = "readmit", "Re-admission"


class DecisionOutcome(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    DECLINED = "declined", "Declined"
    RETURNED = "returned", "Returned"
    CANCELLED = "cancelled", "Withdrawn"


class VisitKind(models.TextChoices):
    INTAKE = "intake", "Intake home visit"
    PRESENCE = "presence", "Presence and welfare visit"
    REASSESSMENT = "reassessment", "Household reassessment"


class VisitOutcome(models.TextChoices):
    DONE = "done", "Done"
    NOT_POSSIBLE = "not_possible", "Not possible"


class VisitNotPossibleReason(models.TextChoices):
    NO_ACCESS = "no_access", "No access"
    SECURITY = "security", "Security"
    FAMILY_MOVED = "family_moved", "Family moved"
    FAMILY_REFUSED = "family_refused", "Family refused"
    CHILD_ABSENT = "child_absent", "Child was absent"
    OTHER = "other", "Other"


class VisitSchool(models.TextChoices):
    REGULAR = "regular", "Attends regularly"
    IRREGULAR = "irregular", "Irregular"
    NOT_ATTENDING = "not_attending", "Not attending"
    NOT_SCHOOL_AGE = "not_school_age", "Not of school age"


class VisitHealth(models.TextChoices):
    GOOD = "good", "Good"
    FAIR = "fair", "Fair"
    POOR = "poor", "Poor"


class SupportReceived(models.TextChoices):
    YES = "yes", "Received"
    PARTLY = "partly", "Partly"
    NO = "no", "Not received"


# The optional wellbeing form (six areas scored 1–4). Never an input of the priority score.
WELLBEING_AREAS = ("nutrition", "shelter_care", "protection", "health", "psychosocial", "education")
WELLBEING_URGENT = 1


class TaskKind(models.TextChoices):
    SUSPENSION_DECISION = "suspension_decision", "Suspension decision (within 3 months)"
    REASSESSMENT = "reassessment", "Household reassessment"
    URGENT_WELLBEING = "urgent_wellbeing", "Urgent: wellbeing"
    COMPLAINT_REVIEW = "complaint_review", "Complaint review"
    # Someone the shield hides the child from made another person record with the child's ID number (duplicates.py).
    DUPLICATE_RECORD = "duplicate_record", "Possible duplicate record"


class TaskStatus(models.TextChoices):
    OPEN = "open", "Open"
    DONE = "done", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class GoalArea(models.TextChoices):
    EDUCATION = "education", "Education"
    HEALTH = "health", "Health"
    INCOME = "income", "Income and livelihood"
    HOUSING = "housing", "Housing"
    FOOD = "food", "Food"
    PSYCHOSOCIAL = "psychosocial", "Psychosocial"
    DOCUMENTS = "documents", "Documents and registration"
    OTHER = "other", "Other"


class GoalStatus(models.TextChoices):
    PLANNED = "planned", "Planned"
    IN_PROGRESS = "in_progress", "In progress"
    ACHIEVED = "achieved", "Achieved"
    NOT_ACHIEVED = "not_achieved", "Not achieved"
    CANCELLED = "cancelled", "Cancelled"


class ConcernType(models.TextChoices):
    ABUSE = "abuse", "Abuse"
    NEGLECT = "neglect", "Neglect"
    CHILD_LABOUR = "child_labour", "Child labour"
    EARLY_MARRIAGE = "early_marriage", "Risk of early marriage"
    EXPLOITATION = "exploitation", "Exploitation"
    VIOLENCE_AT_HOME = "violence_at_home", "Violence at home"
    OTHER = "other", "Other"


class RiskLevel(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    IMMEDIATE = "immediate", "Immediate"


class ConcernStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed"


class ConcernSource(models.TextChoices):
    MANUAL = "manual", "Opened manually"
    ASSESSMENT = "assessment", "Flag in the household assessment"
    WELLBEING = "wellbeing", "Wellbeing form (protection area scored 1)"
