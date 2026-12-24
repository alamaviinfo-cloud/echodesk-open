"""What an orphan spreadsheet can carry: children, their files, the caregiver, the parents' status and education
basics. Field keys are the API contract with the import screen (translated by key)."""

from api.table_import.mapping import ImportField
from api.table_import.values import choice_lookup

FIELDS: tuple[ImportField, ...] = (
    # The file number this system gave (CF-000001): only finds an existing file (update mode), never creates one.
    ImportField(
        "file_number",
        (
            "sistem dosya no",
            "sistem dosya numarası",
            "system file no",
            "system file number",
        ),
    ),
    ImportField(
        "legacy_code",
        (
            "eski kod",
            "eski no",
            "eski dosya no",
            "dosya no",
            "yetim no",
            "kayıt no",
            "sıra no",
            "legacy code",
            "old code",
            "orphan id",
            "file no",
        ),
    ),
    ImportField(
        "full_name",
        (
            "ad soyad",
            "adı soyadı",
            "adi soyadi",
            "çocuğun adı soyadı",
            "yetimin adı soyadı",
            "isim soyisim",
            "full name",
            "child name",
            "name",
        ),
    ),
    ImportField("first_name", ("ad", "adı", "adi", "çocuğun adı", "first name", "given name"), required=True),
    # Not required: like the create screen, a child may have no family name.
    ImportField("last_name", ("soyad", "soyadı", "soyadi", "surname", "last name", "family name")),
    ImportField("gender", ("cinsiyet", "cinsiyeti", "gender", "sex")),
    ImportField("date_of_birth", ("doğum tarihi", "dogum tarihi", "d. tarihi", "birth date", "date of birth", "dob")),
    ImportField(
        "birth_date_estimated",
        (
            "doğum tarihi tahmini",
            "tahmini",
            "tahmini doğum",
            "estimated birth date",
            "birth date estimated",
            "estimated",
        ),
    ),
    ImportField(
        "household_ref",
        (
            "hane kodu",
            "hane no",
            "aile no",
            "aile kodu",
            "hane",
            "household code",
            "household",
            "family id",
            "family no",
        ),
    ),
    ImportField("household_head", ("hane reisi", "aile reisi", "head of household", "household head")),
    ImportField("household_phone", ("hane telefonu", "aile telefonu", "telefon", "phone", "household phone")),
    ImportField("district", ("ilçe", "ilce", "ilçesi", "district")),
    ImportField("address", ("adres", "açık adres", "ev adresi", "hane adresi", "address", "home address")),
    ImportField(
        "family_size",
        ("aile nüfusu", "hane nüfusu", "aile birey sayısı", "kişi sayısı", "family size", "household size"),
    ),
    ImportField("community", ("topluluk", "toplum", "community")),
    ImportField("country", ("ülke", "country")),
    ImportField("city", ("şehir", "il", "city")),
    ImportField(
        "father_name", ("baba adı", "babanın adı", "babasının adı", "baba adı soyadı", "father name", "father's name")
    ),
    ImportField("father_status", ("baba durumu", "babanın durumu", "babası", "father status", "father")),
    ImportField(
        "father_date",
        (
            "babanın vefat tarihi",
            "baba vefat tarihi",
            "baba kayıp tarihi",
            "babanın kayıp tarihi",
            "father date",
            "father death date",
        ),
    ),
    ImportField("father_cause", ("baba vefat nedeni", "babanın vefat nedeni", "father cause", "father cause of death")),
    ImportField(
        "mother_name", ("anne adı", "annenin adı", "annesinin adı", "anne adı soyadı", "mother name", "mother's name")
    ),
    ImportField("mother_status", ("anne durumu", "annenin durumu", "annesi", "mother status", "mother")),
    ImportField(
        "mother_date",
        ("annenin vefat tarihi", "anne vefat tarihi", "anne kayıp tarihi", "mother date", "mother death date"),
    ),
    ImportField("mother_cause", ("anne vefat nedeni", "annenin vefat nedeni", "mother cause", "mother cause of death")),
    ImportField("lives_with", ("kiminle yaşıyor", "kiminle kalıyor", "yaşadığı kişi", "lives with")),
    ImportField(
        "caregiver_name", ("bakım veren", "bakım verenin adı", "vasi", "veli", "veli adı", "caregiver", "guardian")
    ),
    ImportField(
        "caregiver_relation",
        ("yakınlık", "bakım veren yakınlığı", "velinin yakınlığı", "caregiver relation", "relation"),
    ),
    ImportField(
        "caregiver_phone",
        ("bakım veren telefonu", "veli telefonu", "vasi telefonu", "caregiver phone", "guardian phone"),
    ),
    ImportField(
        "caregiver_work",
        (
            "bakım verenin işi",
            "bakım veren işi",
            "velinin işi",
            "veli mesleği",
            "velinin mesleği",
            "bakım verenin mesleği",
            "caregiver work",
            "caregiver occupation",
            "guardian occupation",
        ),
    ),
    ImportField("legal_representative", ("yasal temsilci", "temsilci türü", "legal representative")),
    ImportField(
        "attends_school",
        ("okula gidiyor mu", "okula devam", "okul durumu", "okula gidiyor", "attends school", "in school"),
    ),
    ImportField("school_type", ("okul türü", "kademe", "okul kademesi", "school type", "school level")),
    ImportField("grade", ("sınıf", "sinif", "sınıfı", "grade", "class")),
    ImportField("status", ("program durumu", "durum", "durumu", "status", "program status", "programme status")),
    ImportField("notes", ("not", "notlar", "açıklama", "notes", "note", "remarks")),
    ImportField(
        "source_partner",
        (
            "kaynak",
            "kaynak kurum",
            "liste kaynağı",
            "listeyi veren",
            "ortak kurum",
            "source",
            "source partner",
            "supplied by",
        ),
    ),
    ImportField("source_period", ("dönem", "kaynak dönemi", "liste dönemi", "period", "source period", "list period")),
    ImportField("intake_date", ("kabul tarihi", "kayıt tarihi", "programa alınış", "intake date")),
    ImportField(
        "id_number",
        (
            "kimlik no",
            "kimlik numarası",
            "tc kimlik no",
            "tc no",
            "tckn",
            "yabancı kimlik no",
            "pasaport no",
            "id number",
            "national id",
        ),
        sensitive=True,
    ),
    ImportField("nationality", ("uyruk", "uyruğu", "vatandaşlık", "nationality"), sensitive=True),
    ImportField(
        "name_native",
        ("kendi dilinde adı", "özgün yazım", "orijinal ad", "native name", "name in own script"),
        sensitive=True,
    ),
    # On the protected identity part of the file (`OrphanIdentity`): `orphans.identity` holders only.
    ImportField("birthplace", ("doğum yeri", "dogum yeri", "birthplace", "place of birth"), sensitive=True),
    ImportField("school_name", ("okul adı", "okulun adı", "school name", "school"), sensitive=True),
)
FIELD_KEYS = frozenset(spec.key for spec in FIELDS)
SENSITIVE_KEYS = frozenset(spec.key for spec in FIELDS if spec.sensitive)


def fields_for(charity_id) -> tuple[ImportField, ...]:
    """The fixed columns and the organization's own active fields. A custom field's column key is
    `custom.<key>` (the file) or `household_custom.<key>` (the household); its header is its label or its key, matched
    like any synonym, so a sheet whose column is titled as the field is labelled maps by itself."""
    from apps.orphans import custom_fields

    custom = tuple(
        ImportField(custom_fields.book_field(d), (d.label, d.key), sensitive=d.sensitive)
        for d in custom_fields.definitions(charity_id)
    )
    return FIELDS + custom


def sensitive_keys(fields: tuple[ImportField, ...]) -> frozenset[str]:
    return frozenset(spec.key for spec in fields if spec.sensitive)


# Where each column lands: (record, attribute). The update mode compares and writes through this; a new column (a
# custom field) adds a line here and one in `FIELDS`. `father_date`/`mother_date` (a date or a bare year), `status`
# (workflow, never changed by an update), `household_ref` (siblings, a move) and the name
# helpers (`full_name`) are handled apart.
FILE, CHILD, HOUSEHOLD, IDENTITY = "file", "child", "household", "identity"
TARGETS: dict[str, tuple[str, str]] = {
    "legacy_code": (FILE, "legacy_code"),
    "birth_date_estimated": (FILE, "birth_date_estimated"),
    "father_name": (FILE, "father_name"),
    "father_status": (FILE, "father_status"),
    "father_cause": (FILE, "father_cause"),
    "mother_name": (FILE, "mother_name"),
    "mother_status": (FILE, "mother_status"),
    "mother_cause": (FILE, "mother_cause"),
    "lives_with": (FILE, "lives_with"),
    "caregiver_name": (FILE, "caregiver_name"),
    "caregiver_relation": (FILE, "caregiver_relation"),
    "caregiver_phone": (FILE, "caregiver_phone"),
    "caregiver_work": (FILE, "caregiver_work"),
    "legal_representative": (FILE, "legal_representative"),
    "attends_school": (FILE, "attends_school"),
    "school_type": (FILE, "school_type"),
    "grade": (FILE, "grade"),
    "intake_date": (FILE, "intake_date"),
    "source_partner": (FILE, "source_partner"),
    "source_period": (FILE, "source_period"),
    "first_name": (CHILD, "first_name"),
    "last_name": (CHILD, "last_name"),
    "gender": (CHILD, "gender"),
    "date_of_birth": (CHILD, "date_of_birth"),
    "notes": (CHILD, "notes"),
    "household_head": (HOUSEHOLD, "head_name"),
    "household_phone": (HOUSEHOLD, "phone"),
    "community": (HOUSEHOLD, "community"),
    "country": (HOUSEHOLD, "country"),
    "city": (HOUSEHOLD, "city"),
    "district": (HOUSEHOLD, "district"),
    "address": (HOUSEHOLD, "address"),
    "family_size": (HOUSEHOLD, "family_size"),
    "id_number": (IDENTITY, "id_number"),
    "nationality": (IDENTITY, "nationality"),
    "name_native": (IDENTITY, "name_native"),
    "birthplace": (IDENTITY, "birthplace"),
    "school_name": (IDENTITY, "school_name"),
}
IDENTITY_KEYS = tuple(key for key, (target, _) in TARGETS.items() if target == IDENTITY)

GENDERS = choice_lookup({
    "erkek": "male", "e": "male", "oğlan": "male", "male": "male", "m": "male", "boy": "male",
    "kız": "female", "kiz": "female", "k": "female", "kadın": "female", "female": "female", "f": "female",
    "girl": "female",
})  # fmt: skip
PARENT_STATUSES = choice_lookup({
    "hayatta": "alive", "sağ": "alive", "yaşıyor": "alive", "alive": "alive", "living": "alive",
    "vefat": "deceased", "vefat etti": "deceased", "ölü": "deceased", "öldü": "deceased", "rahmetli": "deceased",
    "şehit": "deceased", "deceased": "deceased", "dead": "deceased",
    "kayıp": "missing", "kayip": "missing", "missing": "missing",
    "alıkonulmuş": "detained", "tutuklu": "detained", "gözaltında": "detained",
    "detained": "detained", "imprisoned": "detained",
    "terk": "abandoned", "terk etti": "abandoned", "terk etmiş": "abandoned", "abandoned": "abandoned",
    "bilinmiyor": "unknown", "unknown": "unknown", "?": "unknown",
})  # fmt: skip
CAUSES = choice_lookup({
    "hastalık": "illness", "illness": "illness", "kaza": "accident", "accident": "accident",
    "savaş": "war", "çatışma": "war", "war": "war", "afet": "disaster", "deprem": "disaster", "disaster": "disaster",
    "diğer": "other", "other": "other", "bilinmiyor": "unknown", "unknown": "unknown",
})  # fmt: skip
LIVES_WITH = choice_lookup({
    "anne": "mother", "annesi": "mother", "mother": "mother", "baba": "father", "babası": "father", "father": "father",
    "büyükanne": "grandparent", "babaanne": "grandparent", "anneanne": "grandparent", "dede": "grandparent",
    "grandparent": "grandparent",
    "amca": "uncle_aunt", "dayı": "uncle_aunt", "hala": "uncle_aunt", "teyze": "uncle_aunt", "uncle": "uncle_aunt",
    "aunt": "uncle_aunt",
    "ağabey": "sibling", "abla": "sibling", "kardeş": "sibling", "sibling": "sibling",
    "akraba": "other_relative", "relative": "other_relative",
    "akraba değil": "non_relative", "akraba olmayan": "non_relative", "non relative": "non_relative",
    "kurum": "institution", "yurt": "institution", "institution": "institution",
})  # fmt: skip
WORK = choice_lookup({
    "düzenli iş": "regular", "düzenli": "regular", "memur": "regular", "işçi": "regular", "maaşlı": "regular",
    "regular": "regular", "employed": "regular",
    "günlük iş": "daily", "günlük": "daily", "gündelik": "daily", "yevmiye": "daily", "daily": "daily",
    "day labour": "daily", "day labor": "daily",
    "kendi işi": "self_employed", "esnaf": "self_employed", "serbest": "self_employed", "çiftçi": "self_employed",
    "self employed": "self_employed",
    "çalışmıyor": "unemployed", "işsiz": "unemployed", "yok": "unemployed", "unemployed": "unemployed",
    "ev işleri": "homemaker", "ev hanımı": "homemaker", "ev kadını": "homemaker", "homemaker": "homemaker",
    "emekli": "retired", "retired": "retired",
    "diğer": "other", "other": "other",
})  # fmt: skip
LEGAL_REPRESENTATIVES = choice_lookup({
    "velayet": "custodial_parent", "velayet sahibi": "custodial_parent", "anne": "custodial_parent",
    "custodial parent": "custodial_parent",
    "vasi": "court_guardian", "mahkeme": "court_guardian", "mahkemece atanmış vasi": "court_guardian",
    "court guardian": "court_guardian", "guardian": "court_guardian",
    "fiili": "de_facto_caregiver", "fiilî": "de_facto_caregiver", "fiili bakım veren": "de_facto_caregiver",
    "de facto": "de_facto_caregiver", "de facto caregiver": "de_facto_caregiver", "caregiver": "de_facto_caregiver",
})  # fmt: skip
SCHOOL_TYPES = choice_lookup({
    "okul öncesi": "preschool", "anaokulu": "preschool", "kreş": "preschool", "preschool": "preschool",
    "ilkokul": "primary", "primary": "primary", "ortaokul": "middle", "middle": "middle",
    "lise": "high", "high": "high", "high school": "high", "meslek lisesi": "vocational", "vocational": "vocational",
    "imam hatip": "religious", "religious": "religious", "üniversite": "university", "university": "university",
    "diğer": "other", "other": "other",
})  # fmt: skip
PROGRAM_STATUSES = choice_lookup({
    "aday": "candidate", "candidate": "candidate",
    "doğrulamada": "in_verification", "in verification": "in_verification",
    "karar bekliyor": "awaiting_decision", "awaiting decision": "awaiting_decision",
    "uygun değil": "not_eligible", "not eligible": "not_eligible",
    "etkin": "active", "aktif": "active", "active": "active", "destekleniyor": "active",
    "askıda": "suspended", "suspended": "suspended",
})  # fmt: skip

TEMPLATE_COLUMNS = (
    ("Old code", "Y-17", "The number in your previous list (kept)."),
    ("First name", "Sara", "Required (or a 'Full name' column)."),
    ("Last name", "Example", "If there is one."),
    ("Gender", "Girl", "Girl / Boy."),
    ("Date of birth", "14.03.2016", "DD.MM.YYYY."),
    ("Birth date estimated", "No", "Yes means the date of birth is an estimate."),
    (
        "Household code",
        "A-1",
        "Siblings share the same code. With a household code already in the system (H-2026-0001) the child joins it.",
    ),
    ("Head of household", "Mary Example", "Name for a new household. If empty, the caregiver's name is used."),
    ("Household phone", "+90 555 000 00 01", ""),
    ("District", "Example district", ""),
    ("Address", "", "Full address of the household."),
    ("Family size", "4", "Number of people living in the household."),
    ("Community", "", ""),
    ("Country", "Example country", ""),
    ("City", "Example city", ""),
    ("Father name", "Adam Example", ""),
    ("Father status", "Deceased", "Alive / Deceased / Missing / Detained / Abandoned / Unknown."),
    ("Father death date", "02.05.2021", "Date of death or disappearance. If only the year is known, write it: 2015."),
    ("Father cause of death", "Illness", "Illness / Accident / War / Disaster / Other."),
    ("Mother name", "Mary Example", ""),
    ("Mother status", "Alive", "Same options as the father status."),
    ("Mother death date", "", ""),
    ("Mother cause of death", "", ""),
    ("Lives with", "Mother", "Mother / Grandparent / Uncle / Sibling / Relative / Non relative / Institution."),
    ("Caregiver", "Mary Example", "Name of the primary caregiver."),
    ("Caregiver relation", "Mother", ""),
    ("Caregiver phone", "+90 555 000 00 01", ""),
    ("Caregiver work", "Day labour", "Regular / Day labour / Self employed / Unemployed / Homemaker / Retired."),
    ("Legal representative", "Custodial parent", "Custodial parent / Court guardian / De facto caregiver."),
    ("Attends school", "Yes", "Yes / No."),
    ("School type", "Primary", "Preschool / Primary / Middle / High / Vocational / Religious."),
    ("Grade", "3", ""),
    ("Program status", "Active", "Candidate / In verification / Awaiting decision / Active. If empty: Candidate."),
    ("Intake date", "01.09.2024", ""),
    ("Notes", "", "A short note about the child."),
    ("Source partner", "", "The organization or partner that supplied the list."),
    ("List period", "", "E.g. 2026 Q3."),
    ("ID number", "", "Only for people with the identity permission; not shown on screen. Otherwise leave it empty."),
    ("Nationality", "", "Only for people with the identity permission. Otherwise leave it empty."),
    ("Name in own script", "", "Only for people with the identity permission. Otherwise leave it empty."),
    ("Birthplace", "", "Only for people with the identity permission. Otherwise leave it empty."),
    ("School name", "", "Only for people with the identity permission. Otherwise leave it empty."),
    ("System file no", "", "Only when updating: the file number in the system (CF-000001). Empty for a new child."),
)
TEMPLATE_NOTES_INTRO = (
    "How to fill it in",
    "One child per row. Write siblings with the same 'Household code'. Delete the made-up example row. "
    "After uploading, a trial run comes first; you see the result before anything is saved. "
    "Missing documents and consents go to the 'To be completed' list. Every import can be undone. "
    "To update existing files, fill the 'Old code' or 'System file no' column and choose the update option: "
    "only filled cells are written, an empty cell deletes nothing.",
)
