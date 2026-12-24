"""What a volunteer spreadsheet can carry: the importable fields, the header words
that find them (Turkish + English), the accepted cell values, and the template.

Field keys are the API contract with the import screen (its dropdown labels are
translated by key), so they are stable names, not always model field names.
"""

from api.table_import.mapping import ImportField
from api.table_import.values import choice_lookup

FIELDS: tuple[ImportField, ...] = (
    ImportField(
        "full_name",
        (
            "ad soyad",
            "adı soyadı",
            "adi soyadi",
            "ad-soyad",
            "isim soyisim",
            "isim",
            "adı ve soyadı",
            "gönüllü adı",
            "full name",
            "name surname",
            "name",
            "volunteer name",
        ),
    ),
    ImportField(
        "first_name", ("ad", "adı", "adi", "ilk ad", "first name", "firstname", "given name", "forename"), required=True
    ),
    ImportField(
        "last_name",
        ("soyad", "soyadı", "soyadi", "soyisim", "soy isim", "surname", "last name", "lastname", "family name"),
        required=True,
    ),
    ImportField(
        "email",
        (
            "e-posta",
            "eposta",
            "e-posta adresi",
            "e-mail",
            "email",
            "mail",
            "mail adresi",
            "elektronik posta",
            "email address",
        ),
        required=True,
    ),
    ImportField(
        "phone",
        (
            "telefon",
            "tel",
            "telefon no",
            "telefon numarası",
            "cep",
            "cep telefonu",
            "cep tel",
            "gsm",
            "mobil",
            "phone",
            "phone number",
            "mobile",
            "cell",
        ),
    ),
    ImportField(
        "date_of_birth",
        (
            "doğum tarihi",
            "dogum tarihi",
            "d. tarihi",
            "doğum günü",
            "birth date",
            "date of birth",
            "dob",
            "birthday",
            "birthdate",
        ),
    ),
    ImportField("gender", ("cinsiyet", "cinsiyeti", "gender", "sex")),
    ImportField("nationality", ("uyruk", "uyruğu", "milliyet", "vatandaşlık", "nationality", "citizenship")),
    ImportField(
        "national_id_number",
        (
            "t.c. kimlik no",
            "tc kimlik no",
            "tc kimlik",
            "tc no",
            "tckn",
            "t.c.",
            "kimlik no",
            "kimlik numarası",
            "tc kimlik numarası",
            "yabancı kimlik no",
            "national id",
            "id number",
            "identity number",
        ),
        sensitive=True,
    ),
    ImportField("city", ("şehir", "il", "yaşadığı şehir", "ikamet ili", "city", "town")),
    ImportField("state", ("bölge", "il / bölge", "eyalet", "state", "province", "region")),
    ImportField("address", ("adres", "açık adres", "ev adresi", "address", "street address")),
    ImportField("postcode", ("posta kodu", "postcode", "post code", "zip", "zip code")),
    ImportField("country", ("ülke", "country")),
    ImportField(
        "skills",
        ("beceriler", "beceri", "yetenekler", "yetenek", "uzmanlık", "uzmanlık alanları", "skills", "skill"),
        multiple=True,
    ),
    ImportField(
        "languages",
        ("diller", "dil", "yabancı dil", "yabancı diller", "bildiği diller", "languages", "language"),
        multiple=True,
    ),
    ImportField("interests", ("ilgi alanları", "ilgi alanı", "ilgi", "interests", "areas of interest"), multiple=True),
    ImportField(
        "availability", ("uygunluk", "müsaitlik", "müsait zaman", "uygun zaman", "uygun zamanlar", "availability")
    ),
    ImportField(
        "hours_per_week",
        ("haftalık saat", "saat/hafta", "haftada kaç saat", "haftalık süre", "hours per week", "weekly hours"),
    ),
    ImportField(
        "volunteer_type", ("gönüllü tipi", "gönüllülük türü", "gönüllülük tipi", "tip", "tür", "volunteer type", "type")
    ),
    ImportField("status", ("durum", "durumu", "gönüllü durumu", "status")),
    ImportField(
        "emergency_contact_name",
        (
            "acil durum kişisi",
            "acil durumda aranacak kişi",
            "acil kişi",
            "acil durum yakını",
            "emergency contact",
            "emergency contact name",
        ),
    ),
    ImportField(
        "emergency_contact_phone",
        ("acil durum telefonu", "acil telefon", "acil durum tel", "emergency phone", "emergency contact phone"),
    ),
    ImportField("motivation", ("motivasyon", "neden gönüllü", "gönüllü olma nedeni", "motivation")),
    ImportField(
        "previous_experience",
        ("deneyim", "önceki deneyim", "tecrübe", "gönüllülük deneyimi", "experience", "previous experience"),
    ),
    ImportField(
        "consent_data",
        (
            "kvkk onayı",
            "kvkk",
            "aydınlatma onayı",
            "kvkk aydınlatma",
            "açık rıza",
            "veri izni",
            "privacy consent",
            "data consent",
            "gdpr",
        ),
    ),
    ImportField(
        "notes",
        ("notlar", "not", "açıklama", "açıklamalar", "notes", "note", "comments"),
        sensitive=True,
        multiple=True,
    ),
)
FIELD_KEYS = frozenset(spec.key for spec in FIELDS)
SENSITIVE_KEYS = frozenset(spec.key for spec in FIELDS if spec.sensitive)

GENDERS = choice_lookup(
    {
        "kadın": "female",
        "kadin": "female",
        "k": "female",
        "bayan": "female",
        "kız": "female",
        "female": "female",
        "f": "female",
        "woman": "female",
        "erkek": "male",
        "e": "male",
        "bay": "male",
        "male": "male",
        "m": "male",
        "man": "male",
        "diğer": "other",
        "other": "other",
        "belirtmek istemiyorum": "prefer_not_to_say",
        "belirtilmemiş": "prefer_not_to_say",
        "prefer not to say": "prefer_not_to_say",
    }
)
AVAILABILITY = choice_lookup(
    {
        "esnek": "flexible",
        "her zaman": "flexible",
        "fark etmez": "flexible",
        "flexible": "flexible",
        "hafta içi": "weekdays",
        "haftaiçi": "weekdays",
        "weekdays": "weekdays",
        "hafta sonu": "weekends",
        "haftasonu": "weekends",
        "weekends": "weekends",
        "akşam": "evenings",
        "akşamları": "evenings",
        "akşamlar": "evenings",
        "evenings": "evenings",
        "tek seferlik": "one_time",
        "bir kerelik": "one_time",
        "one time": "one_time",
        "etkinlik bazlı": "event_based",
        "etkinliklerde": "event_based",
        "event based": "event_based",
    }
)
VOLUNTEER_TYPES = choice_lookup(
    {
        "sürekli": "continuous",
        "düzenli": "continuous",
        "continuous": "continuous",
        "proje bazlı": "project_based",
        "proje": "project_based",
        "project based": "project_based",
        "sezonluk": "seasonal",
        "mevsimlik": "seasonal",
        "seasonal": "seasonal",
        "etkinlik bazlı": "event_based",
        "etkinlik": "event_based",
        "event based": "event_based",
    }
)
# Risk is computed from activity, so a sheet can't set it.
STATUSES = choice_lookup(
    {
        "başvurdu": "applied",
        "başvuru": "applied",
        "yeni": "applied",
        "applied": "applied",
        "inceleniyor": "under_review",
        "değerlendirmede": "under_review",
        "under review": "under_review",
        "onaylandı": "approved",
        "onaylı": "approved",
        "approved": "approved",
        "aktif": "active",
        "etkin": "active",
        "active": "active",
        "pasif": "inactive",
        "inaktif": "inactive",
        "inactive": "inactive",
        "ayrıldı": "leaved",
        "ayrılan": "leaved",
        "ayrılmış": "leaved",
        "left": "leaved",
        "leaved": "leaved",
        "reddedildi": "rejected",
        "red": "rejected",
        "rejected": "rejected",
    }
)
DEFAULT_STATUSES = ("applied", "under_review", "approved", "active", "inactive")
SKILL_LEVELS = choice_lookup(
    {
        "başlangıç": "beginner",
        "temel": "beginner",
        "beginner": "beginner",
        "basic": "beginner",
        "orta": "intermediate",
        "intermediate": "intermediate",
        "iyi": "intermediate",
        "uzman": "expert",
        "ileri": "expert",
        "çok iyi": "expert",
        "expert": "expert",
        "advanced": "expert",
    }
)
LANGUAGE_LEVELS = choice_lookup(
    {
        "temel": "basic",
        "başlangıç": "basic",
        "az": "basic",
        "basic": "basic",
        "beginner": "basic",
        "orta": "conversational",
        "konuşma": "conversational",
        "iyi": "conversational",
        "intermediate": "conversational",
        "conversational": "conversational",
        "ileri": "fluent",
        "akıcı": "fluent",
        "çok iyi": "fluent",
        "fluent": "fluent",
        "advanced": "fluent",
        "anadil": "native",
        "ana dil": "native",
        "native": "native",
        "mother tongue": "native",
    }
)

# The template: English headers (they are synonyms above, so the template maps itself).
TEMPLATE_EXAMPLE_EMAIL = "jane.example@example.org"
TEMPLATE_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("First name", "Jane", "Required (or a single “Full name” column)."),
    ("Last name", "Example", "Required."),
    ("Email", TEMPLATE_EXAMPLE_EMAIL, "Required and unique in the organization; a match counts as a duplicate."),
    (
        "Phone",
        "+90 555 000 00 01",
        "Turkish numbers are converted to +90 5xx xxx xx xx; write foreign numbers with +.",
    ),
    ("Date of birth", "12.04.1990", "DD.MM.YYYY, DD/MM/YYYY, YYYY-MM-DD or “12 April 1990”."),
    ("Gender", "Female", "Female, Male, Other, Prefer not to say."),
    ("Nationality", "", ""),
    (
        "National ID",
        "",
        "Sensitive data: only authorised people see it; the check digits of an 11-digit Turkish ID are verified.",
    ),
    ("City", "Example city", ""),
    ("Address", "", ""),
    (
        "Skills",
        "First aid (expert), Photography",
        "Separate with commas; level in brackets: basic, intermediate, expert.",
    ),
    (
        "Languages",
        "English (advanced), Arabic (basic)",
        "Separate with commas; level: basic, intermediate, advanced, native.",
    ),
    ("Interests", "Education, Children", "Separate with commas."),
    ("Availability", "Weekends", "Flexible, Weekdays, Weekends, Evenings, One time, Event based."),
    ("Hours per week", "4-8", "One number or a range (4-8)."),
    ("Volunteer type", "Continuous", "Continuous, Project based, Seasonal, Event based."),
    (
        "Status",
        "Active",
        "Applied, Under review, Approved, Active, Inactive, Left; if empty, the status chosen on import.",
    ),
    ("Emergency contact", "John Example", ""),
    ("Emergency phone", "+90 555 000 00 02", ""),
    ("Privacy consent", "Yes", "Yes/No — write “Yes” only if consent was really given."),
    ("Notes", "", "Internal notes; sensitive data, only authorised people see it."),
)
TEMPLATE_NOTES_INTRO = (
    "Example row",
    "The example in row 2 is not imported; delete it and write your own rows. Column order and titles are free — "
    "on the import screen you can change which column goes to which field.",
)
