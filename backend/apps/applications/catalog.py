"""The standard record fields an application question can fill, per form kind.

A question with `maps_to` writes its answer into the record the application
creates (volunteer; beneficiary + household). Sensitivity follows the record's own
lists (`apps.*.sensitive`), so a value hidden on the record is hidden on the
application too. `choices` are fixed values the frontend translates; an empty tuple
on a select/multi-select means the staff write the options.
"""

from dataclasses import dataclass

from apps.beneficiaries.sensitive import BENEFICIARY_FIELDS, HOUSEHOLD_FIELDS
from apps.volunteers.sensitive import VOLUNTEER_SENSITIVE_FIELDS

VOLUNTEER = "volunteer"
BENEFICIARY = "beneficiary"

# Where a mapped answer lands.
ON_VOLUNTEER = "volunteer"
ON_SKILLS = "volunteer_skills"
ON_LANGUAGES = "volunteer_languages"
ON_BENEFICIARY = "beneficiary"
ON_HOUSEHOLD = "household"
# The phone/e-mail of a household head is kept on both the person and the household.
ON_BENEFICIARY_AND_HOUSEHOLD = "beneficiary_and_household"
# Kept with the application only (never copied to a record): answers staff read to decide, filter and export by
# (school, occupation, NGO experience). They serve the assessment only, so they go with the application.
ON_APPLICATION = "application"


@dataclass(frozen=True)
class StandardField:
    key: str
    field_type: str
    target: str
    model_field: str = ""
    choices: tuple[str, ...] = ()
    # Always on the form and always required: the record cannot exist without it.
    locked: bool = False
    max_length: int = 255
    min_value: int | None = None
    max_value: int | None = None

    @property
    def sensitive(self) -> bool:
        field = self.model_field or self.key
        if self.target == ON_VOLUNTEER:
            return field in VOLUNTEER_SENSITIVE_FIELDS
        if self.target == ON_HOUSEHOLD:
            return field in HOUSEHOLD_FIELDS
        if self.target == ON_BENEFICIARY_AND_HOUSEHOLD:
            return field in BENEFICIARY_FIELDS or field in HOUSEHOLD_FIELDS
        if self.target == ON_BENEFICIARY:
            return field in BENEFICIARY_FIELDS
        return False

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "field_type": self.field_type,
            "choices": list(self.choices),
            "sensitive": self.sensitive,
            "locked": self.locked,
        }


def _v(key, field_type, model_field="", target=ON_VOLUNTEER, **options) -> StandardField:
    return StandardField(key, field_type, target, model_field or key, **options)


def _b(key, field_type, model_field="", target=ON_BENEFICIARY, **options) -> StandardField:
    return StandardField(key, field_type, target, model_field or key, **options)


VOLUNTEER_GENDERS = ("female", "male", "other", "prefer_not_to_say")
AVAILABILITY = ("flexible", "weekdays", "weekends", "evenings", "one_time", "event_based")

VOLUNTEER_FIELDS: tuple[StandardField, ...] = (
    _v("first_name", "text", locked=True, max_length=150),
    _v("last_name", "text", locked=True, max_length=150),
    _v("email", "email", locked=True, max_length=254),
    _v("phone", "phone", max_length=50),
    _v("date_of_birth", "date"),
    _v("gender", "select", choices=VOLUNTEER_GENDERS),
    _v("city", "text", max_length=100),
    _v("address", "text", "address_line1"),
    _v("nationality", "text", max_length=100),
    _v("national_id_number", "text", max_length=100),
    _v("availability_frequency", "select", choices=AVAILABILITY),
    _v("hours_per_week", "number", "hours_per_week_max", min_value=0, max_value=168),
    _v("earliest_start_date", "date"),
    _v("willing_to_travel", "yes_no"),
    _v("interests", "multi_select"),
    _v("skills", "text", "", target=ON_SKILLS, max_length=500),
    _v("languages", "text", "", target=ON_LANGUAGES, max_length=500),
    _v("motivation", "long_text", max_length=5000),
    _v("previous_experience", "long_text", max_length=5000),
    _v("emergency_contact_name", "text"),
    _v("emergency_contact_phone", "phone", max_length=50),
    _v("accessibility_needs", "long_text", max_length=2000),
    _v("dietary_restrictions", "text", max_length=500),
    _v("photo_release", "yes_no", "agreed_photo_release"),
    # Questions with no column on the volunteer record.
    _v("school", "text", "", target=ON_APPLICATION, max_length=200),
    _v("occupation", "text", "", target=ON_APPLICATION, max_length=200),
    _v("ngo_experience", "yes_no", "", target=ON_APPLICATION),
    _v("interests_other", "text", "", target=ON_APPLICATION, max_length=200),
)

# Labels of the fixed choices of volunteer questions in every form language: the form shows them instead of the
# codes (`forms._clean_field` writes them into the question's translations).
CHOICE_LABELS: dict[str, dict[str, str]] = {
    "female": {"tr": "Kadın", "en": "Female", "ar": "أنثى"},
    "male": {"tr": "Erkek", "en": "Male", "ar": "ذكر"},
    "other": {"tr": "Diğer", "en": "Other", "ar": "آخر"},
    "prefer_not_to_say": {"tr": "Belirtmek istemiyorum", "en": "Prefer not to say", "ar": "أفضّل عدم الإفصاح"},
    "flexible": {"tr": "Esnek", "en": "Flexible", "ar": "مرن"},
    "weekdays": {"tr": "Hafta içi", "en": "Weekdays", "ar": "أيام الأسبوع"},
    "weekends": {"tr": "Hafta sonu", "en": "Weekends", "ar": "عطلات نهاية الأسبوع"},
    "evenings": {"tr": "Akşamları", "en": "Evenings", "ar": "المساء"},
    "one_time": {"tr": "Bir kerelik", "en": "One time", "ar": "مرة واحدة"},
    "event_based": {"tr": "Etkinlik bazında", "en": "For events", "ar": "حسب الفعاليات"},
}

BENEFICIARY_GENDERS = ("female", "male", "other")
DOCUMENT_TYPES = ("national_id", "passport", "temp_protection", "none")
MARITAL_STATUSES = ("single", "married", "widowed", "divorced")
INCOME_LEVELS = ("none", "low", "medium", "high")
SHELTER_TYPES = ("rented", "owned", "camp", "temporary", "with_relatives")
VULNERABILITIES = (
    "none",
    "orphan",
    "widow",
    "disabled",
    "elderly",
    "chronic",
    "single_parent",
    "unaccompanied_minor",
)

BENEFICIARY_FIELDS_CATALOG: tuple[StandardField, ...] = (
    _b("first_name", "text", locked=True, max_length=150),
    _b("last_name", "text", max_length=150),
    _b("phone", "phone", target=ON_BENEFICIARY_AND_HOUSEHOLD, max_length=50),
    _b("email", "email", target=ON_HOUSEHOLD, max_length=254),
    _b("date_of_birth", "date"),
    _b("gender", "select", choices=BENEFICIARY_GENDERS),
    _b("national_id_number", "text", max_length=100),
    _b("document_type", "select", choices=DOCUMENT_TYPES),
    _b("community", "text", max_length=100),
    _b("marital_status", "select", choices=MARITAL_STATUSES),
    _b("language", "text", max_length=60),
    _b("household_size", "number", "family_size", target=ON_HOUSEHOLD, min_value=1, max_value=30),
    _b("address", "long_text", target=ON_HOUSEHOLD, max_length=1000),
    _b("district", "text", target=ON_HOUSEHOLD, max_length=120),
    _b("city", "text", target=ON_HOUSEHOLD, max_length=120),
    _b("income_level", "select", target=ON_HOUSEHOLD, choices=INCOME_LEVELS),
    _b("shelter_type", "select", target=ON_HOUSEHOLD, choices=SHELTER_TYPES),
    _b("is_refugee", "yes_no", target=ON_HOUSEHOLD),
    _b("aid_needs", "multi_select", "tags"),
    _b("vulnerability", "select", choices=VULNERABILITIES),
    _b("disability_type", "text", max_length=100),
    _b("situation", "long_text", "notes", max_length=5000),
)


CATALOG: dict[str, dict[str, StandardField]] = {
    VOLUNTEER: {f.key: f for f in VOLUNTEER_FIELDS},
    BENEFICIARY: {f.key: f for f in BENEFICIARY_FIELDS_CATALOG},
}


def standard_field(kind: str, key: str) -> StandardField | None:
    return CATALOG.get(kind, {}).get(key)


def locked_keys(kind: str) -> list[str]:
    return [f.key for f in CATALOG.get(kind, {}).values() if f.locked]


# What a new form starts with (the builder can remove all but the locked ones).
DEFAULT_FIELDS: dict[str, tuple[tuple[str, bool], ...]] = {
    VOLUNTEER: (
        ("first_name", True),
        ("last_name", True),
        ("email", True),
        ("phone", True),
        ("city", False),
        ("availability_frequency", False),
        ("motivation", False),
    ),
    BENEFICIARY: (
        ("first_name", True),
        ("last_name", True),
        ("phone", True),
        ("household_size", True),
        ("district", False),
        ("city", True),
        ("aid_needs", False),
        ("situation", False),
    ),
}

DEFAULT_CONSENT_TEXT: dict[str, str] = {
    VOLUNTEER: (
        "Privacy notice: the name, contact details and volunteering information you share in this form are processed "
        "by {charity} only to assess your volunteer application, to contact you and to plan volunteer activities. "
        "Your information is not shared with third parties; it is deleted at the end of the legal retention periods. "
        "You can contact the organization about your right to access your information and to ask for it to be "
        "corrected or deleted.\n\n"
        "I have read the text above; I give my explicit consent to my personal data being processed for these "
        "purposes."
    ),
    BENEFICIARY: (
        "Privacy notice: the identity, contact, household and needs information you share in this form, and special "
        "category data such as your health (if any), are processed by {charity} only to assess your request for "
        "help, to verify your need and to deliver help. Only authorised staff see this information; it is not shared "
        "with third parties without your permission and is deleted at the end of the legal retention periods. You "
        "can contact the organization about your right to access your information and to ask for it to be "
        "corrected or deleted.\n\n"
        "I have read the text above; I give my explicit consent to my personal data, including special category "
        "data, being processed for these purposes."
    ),
}

DEFAULT_THANK_YOU: dict[str, str] = {
    VOLUNTEER: "Thank you very much for your application. Our team will review it and get back to you soon.",
    BENEFICIARY: (
        "We have received your application. Our team will review it carefully and contact you. "
        "We are with you during this time."
    ),
}

# Labels of the default questions when a form is created without a field list (API callers);
# the builder sends its own labels in the UI language.
DEFAULT_LABELS = {
    "first_name": "Your first name",
    "last_name": "Your last name",
    "email": "Your e-mail address",
    "phone": "Your phone number",
    "city": "The city you live in",
    "district": "District",
    "availability_frequency": "When can you volunteer?",
    "motivation": "Why do you want to volunteer?",
    "household_size": "How many people live in your household?",
    "aid_needs": "What do you need support with?",
    "situation": "Can you briefly describe your situation?",
}

DEFAULT_AID_NEEDS = ("Food", "Clothing", "Rent", "Bills", "Education", "Health", "Other")
DEFAULT_INTERESTS = ("Events", "Distribution", "Education", "Health", "Office work", "Social media")
