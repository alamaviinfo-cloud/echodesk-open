"""What an assessment spreadsheet can carry. One row per person; rows with the same household reference
("household code / form no") form one household and its assessment, the household's columns are read from the first row
that fills them. A row without a person's name only carries household columns.

Field keys are the API contract with the import screen (its labels are translated by key) and match the
assessment's own fields; choice cells accept the English key or the Turkish label (`TR_LABELS`).
The row schema is deliberately the assessment's own (`AssessmentData` + roster rows), so the photo import feeds the
same validation.
"""

from api.table_import.mapping import ImportField
from apps.assessments import choices
from apps.assessments.sensitive import SENSITIVE_FIELDS, SPECIAL_FIELDS

TR_LABELS: dict[str, tuple[str, ...]] = {
    # common
    "yes": ("evet", "var"),
    "no": ("hayır", "yok"),
    "unknown": ("bilinmiyor", "bilmiyor"),
    "other": ("diğer", "başka"),
    "none": ("yok", "hiç"),
    "female": ("kadın", "kız", "k"),
    "male": ("erkek", "e"),
    "home": ("ev", "evde"),
    "office": ("ofis", "ofiste", "dernek", "vakıf"),
    "head": ("hane reisi", "reis", "kendisi"),
    "spouse": ("eşi", "eş"),
    "other_adult": ("başka yetişkin",),
    "guardian": ("vasi", "veli"),
    "ar": ("arapça",),
    "en": ("ingilizce",),
    "es": ("ispanyolca",),
    "fa": ("farsça",),
    "fr": ("fransızca",),
    "ku": ("kürtçe",),
    "ps": ("peştuca",),
    "ru": ("rusça",),
    "so": ("somalice",),
    "tr": ("türkçe",),
    "uk": ("ukraynaca",),
    "ur": ("urduca",),
    # marital, relations
    "married": ("evli",),
    "widowed": ("dul",),
    "divorced": ("boşanmış",),
    "separated": ("ayrı", "ayrı yaşıyor"),
    "single": ("bekâr", "bekar"),
    "mother": ("anne",),
    "father": ("baba",),
    "grandparent": ("büyükanne", "büyükbaba", "dede", "nine", "babaanne", "anneanne"),
    "other_relative": ("akraba", "diğer akraba"),
    "child": ("çocuk", "çocuğu", "oğlu", "kızı"),
    "grandchild": ("torun",),
    "parent": ("ebeveyn", "annesi", "babası"),
    "sibling": ("kardeş", "kardeşi"),
    # education
    "literate": ("okur yazar", "okuryazar"),
    "primary": ("ilkokul",),
    "middle": ("ortaokul",),
    "high": ("lise",),
    "vocational": ("meslek lisesi", "meslek okulu"),
    "university": ("üniversite", "lisans"),
    "postgraduate": ("yüksek lisans", "doktora"),
    "partly": ("kısmen", "biraz"),
    # support, legal
    "relatives": ("akrabalar",),
    "neighbours": ("komşular",),
    "community": ("topluluk", "cemaat"),
    "religious": ("cami", "dini kurum"),
    "ngo": ("stk", "dernek/vakıf"),
    "citizen": ("vatandaş", "tc vatandaşı"),
    "residence_permit": ("ikamet izni", "oturma izni"),
    "temporary_protection": ("geçici koruma",),
    "international_protection_applicant": ("uluslararası koruma", "uluslararası koruma başvurusu"),
    "unregistered": ("kayıtsız",),
    "prefer_not_to_say": ("paylaşmak istemiyor", "belirtmek istemiyor"),
    "id_card": ("kimlik kartı", "nüfus cüzdanı"),
    "residence_permit_card": ("ikamet kartı",),
    "temporary_protection_id": ("geçici koruma kimliği", "yabancı kimlik"),
    "passport": ("pasaport",),
    "application_document": ("başvuru belgesi",),
    # income
    "regular_job": ("düzenli iş", "maaş"),
    "daily_work": ("günlük iş", "yevmiye"),
    "own_business": ("kendi işi",),
    "relative_support": ("akraba desteği",),
    "state_aid": ("devlet yardımı",),
    "ngo_aid": ("stk yardımı",),
    "no_income": ("gelir yok", "geliri yok"),
    "under_5000": ("5000 altı", "0-5000"),
    "5000_10000": ("5000-10000",),
    "10000_20000": ("10000-20000",),
    "20000_30000": ("20000-30000",),
    "over_30000": ("30000 üstü", "30000+"),
    "state_orphan_aid": ("öksüz ve yetim yardımı", "yetim aylığı"),
    "social_economic_support": ("sed", "sosyal ekonomik destek"),
    "municipality": ("belediye",),
    "other_foundation": ("başka vakıf", "başka dernek"),
    # housing, food, health
    "rent": ("kira", "kirada"),
    "owned": ("mülk", "kendi evi"),
    "state_free": ("devlet", "devletçe ücretsiz"),
    "free_by_relatives": ("akraba yanında", "ücretsiz akraba"),
    "stove": ("soba",),
    "natural_gas": ("doğalgaz", "doğal gaz"),
    "electric": ("elektrik",),
    "central": ("merkezi",),
    "damp": ("rutubet", "nem"),
    "overcrowded": ("kalabalık",),
    "eviction_risk": ("tahliye riski",),
    "poor_sanitation": ("hijyen sorunu", "tuvalet sorunu"),
    "no_heating": ("ısınma yok",),
    "unsafe_building": ("güvensiz bina",),
    "never": ("hiç", "hayır"),
    "sometimes": ("bazen",),
    "often": ("sık", "sıklıkla"),
    "adequate": ("yeterli",),
    "partial": ("kısmen yeterli",),
    "insufficient": ("yetersiz",),
    "good": ("iyi",),
    "limited": ("sınırlı",),
    "no_difficulty": ("zorluk yok",),
    "some_difficulty": ("biraz zorluk",),
    "a_lot_of_difficulty": ("çok zorluk",),
    "cannot_do": ("hiç yapamıyor", "yapamıyor"),
    # interventions, empowerment
    "orphan_sponsorship": ("yetim sponsorluğu", "yetim"),
    "education_support": ("eğitim desteği", "eğitim"),
    "vocational_training": ("meslek eğitimi",),
    "income_project": ("gelir getirici proje", "gelir projesi"),
    "monthly_food": ("aylık gıda", "gıda"),
    "hygiene_kit": ("hijyen kiti", "hijyen"),
    "winter_kit": ("kışlık", "kış kiti"),
    "health": ("sağlık",),
    "housing": ("barınma",),
    "psychosocial": ("psikososyal destek", "psikososyal"),
    "livelihood": ("uzun vadeli geçim", "geçim projesi"),
    "scholarship": ("burs", "yükseköğrenim", "yükseköğrenim ve burs"),
    "new_business": ("iş kurma", "yeni iş"),
    "business_support": ("mevcut işe destek",),
    "employment": ("istihdam", "iş"),
    # school / work
    "not_school_age": ("okul çağında değil",),
    "in_school": ("okula gidiyor", "öğrenci"),
    "out_of_school": ("okula gitmiyor",),
    "working": ("çalışıyor",),
    "unemployed": ("işsiz",),
    "homemaker": ("ev hanımı",),
    "retired": ("emekli",),
    "unable": ("çalışamaz",),
}


def lookup_for(values: tuple[str, ...]) -> dict[str, str]:
    """Synonym (folded later) → key, for one choice set."""
    table = {}
    for value in values:
        table[value] = value
        for word in TR_LABELS.get(value, ()):
            table.setdefault(word, value)
    return table


H = "household"
M = "member"


def _f(key, *synonyms, required=False):
    return ImportField(key, synonyms, required=required, sensitive=key in SENSITIVE_FIELDS or key in SPECIAL_FIELDS)


FIELDS: tuple[ImportField, ...] = (
    _f(
        "household_ref",
        "hane no",
        "hane kodu",
        "form no",
        "değerlendirme kodu",
        "kod",
        "household code",
        "assessment code",
        "household id",
        required=True,
    ),
    _f("head_full_name", "hane reisi", "hane reisinin adı", "reis adı soyadı", "head of household", "head name"),
    _f("phone", "telefon", "tel", "cep", "gsm", "phone"),
    _f("address", "adres", "açık adres", "address"),
    _f("community", "topluluk", "köken topluluk", "community"),
    _f("city", "şehir", "il", "city"),
    _f("district", "ilçe", "district"),
    _f("country", "ülke", "country"),
    _f("region", "bölge", "mahalle", "region", "area"),
    _f("visit_date", "ziyaret tarihi", "tarih", "visit date", "date"),
    _f("collector_name", "veri toplayan", "görüşmeci", "anketör", "collector", "enumerator"),
    _f("interview_place", "görüşme yeri", "interview place"),
    _f("consent_given", "rıza", "rıza alındı", "onay", "consent"),
    _f("consent_by", "rızayı veren", "consent by"),
    _f("consent_language", "rıza dili", "consent language"),
    _f("head_gender", "reis cinsiyeti", "hane reisi cinsiyet", "head gender"),
    _f("head_birth_year", "reis doğum yılı", "hane reisi doğum yılı", "head birth year"),
    _f("head_marital_status", "medeni durum", "medeni hali", "marital status"),
    _f("head_relation_to_children", "çocuklara yakınlığı", "çocuklarla yakınlık", "relation to children"),
    _f("mother_education", "anne eğitim", "annenin eğitimi", "mother education"),
    _f("father_education", "baba eğitim", "babanın eğitimi", "father education"),
    _f("literacy", "okuma yazma", "literacy"),
    _f("languages", "konuşulan diller", "diller", "languages"),
    _f("total_members", "hane büyüklüğü", "toplam kişi", "kişi sayısı", "household size", "total members"),
    _f("adults", "yetişkin sayısı", "yetişkin", "adults"),
    _f("children_under_18", "18 yaş altı", "çocuk sayısı", "children"),
    _f("elderly_over_60", "60 yaş üstü", "yaşlı sayısı", "elderly"),
    _f("pregnant_or_lactating", "hamile emziren", "hamile veya emziren", "pregnant"),
    _f("members_with_disability", "engelli birey sayısı", "engelli sayısı", "disabled members"),
    _f("school_age_out_of_school", "okula gitmeyen çocuk", "okula gitmeyen", "out of school"),
    _f("origin_country", "köken ülke", "geldiği ülke", "origin country"),
    _f("origin_region", "köken bölge", "geldiği bölge", "origin region"),
    _f("left_origin_on", "ayrılış tarihi", "ülkeden ayrılış", "left on"),
    _f("arrived_on", "varış tarihi", "ülkeye varış", "arrived on"),
    _f("legal_status", "hukuki statü", "yasal statü", "legal status"),
    _f("document_type", "belge türü", "document type"),
    _f("document_number", "belge no", "belge numarası", "kimlik no", "document number"),
    _f("has_support_nearby", "yakında destek", "destek ağı", "support nearby"),
    _f("support_from", "destek veren", "kimden destek", "support from"),
    _f("support_note", "destek notu", "support note"),
    _f("income_sources", "gelir kaynağı", "gelir kaynakları", "income sources", "income source"),
    _f("working_members", "çalışan kişi sayısı", "çalışan sayısı", "working members"),
    _f("monthly_income_band", "aylık gelir", "gelir bandı", "monthly income"),
    _f("has_debt", "borç", "borç var mı", "debt"),
    _f("other_aid", "aldığı yardımlar", "diğer yardımlar", "other aid"),
    _f("other_aid_note", "yardım notu", "other aid note"),
    _f("housing_type", "barınma türü", "konut türü", "housing type"),
    _f("monthly_rent", "kira tutarı", "aylık kira", "rent", "monthly rent"),
    _f("rooms", "oda sayısı", "rooms"),
    _f("heating", "ısınma", "heating"),
    _f("housing_problems", "konut sorunları", "barınma sorunları", "housing problems"),
    _f("meal_skipping", "öğün atlama", "meal skipping"),
    _f("food_access", "gıdaya erişim", "food access"),
    _f("chronic_illness", "kronik hastalık", "chronic illness"),
    _f("healthcare_access", "sağlığa erişim", "healthcare access"),
    _f("regular_medication", "düzenli ilaç", "regular medication"),
    _f("wg_seeing", "görme", "seeing"),
    _f("wg_hearing", "işitme", "hearing"),
    _f("wg_walking", "yürüme", "walking"),
    _f("wg_remembering", "hatırlama", "remembering"),
    _f("wg_self_care", "öz bakım", "self care"),
    _f("wg_communicating", "iletişim", "communicating"),
    _f("observation", "gözlem", "değerlendirenin gözlemi", "observation"),
    _f("interventions", "önerilen müdahaleler", "müdahaleler", "öneriler", "interventions"),
    _f("mother_needs", "anne güçlendirme", "annenin ihtiyaçları", "mother needs"),
    _f("mother_vocational_field", "anne meslek alanı", "mother vocational field"),
    _f("father_needs", "baba güçlendirme", "babanın ihtiyaçları", "father needs"),
    _f("father_vocational_field", "baba meslek alanı", "father vocational field"),
    _f("protection_concern", "koruma kaygısı", "protection concern"),
    _f("member_name", "üye adı soyadı", "kişi adı soyadı", "ad soyad", "member name", "person name"),
    _f("member_birth_year", "üye doğum yılı", "doğum yılı", "birth year"),
    _f("member_gender", "üye cinsiyeti", "cinsiyet", "gender"),
    _f("member_relation", "reise yakınlığı", "yakınlık", "relation"),
    _f("member_school_work", "okul iş durumu", "okul/iş durumu", "school work"),
    _f("member_needs", "üye güçlendirme", "gencin ihtiyaçları", "member needs"),
)

MEMBER_KEYS = (
    "member_name",
    "member_birth_year",
    "member_gender",
    "member_relation",
    "member_school_work",
    "member_needs",
)
INT_FIELDS = (
    "head_birth_year",
    "total_members",
    "adults",
    "children_under_18",
    "elderly_over_60",
    "pregnant_or_lactating",
    "members_with_disability",
    "school_age_out_of_school",
    "working_members",
    "rooms",
    "member_birth_year",
)
DATE_FIELDS = ("visit_date", "left_origin_on", "arrived_on")
BOOL_FIELDS = ("consent_given", "protection_concern")
DECIMAL_FIELDS = ("monthly_rent",)
SENSITIVE_KEYS = frozenset(f.key for f in FIELDS if f.sensitive) | {
    "member_name",
    "member_birth_year",
    "phone",
    "address",
}

CHOICE_SETS = {
    **choices.SINGLE_CHOICES,
    **choices.MULTI_CHOICES,
    "member_gender": choices.GENDERS,
    "member_relation": choices.MEMBER_RELATIONS,
    "member_school_work": choices.SCHOOL_WORK,
    "member_needs": choices.EMPOWERMENT_NEEDS,
}
MULTI_KEYS = (*choices.MULTI_CHOICES, "member_needs")

TEMPLATE_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("Household code", "HHA-001", "Required. The same value on every row of a household. Kept as the old code."),
    ("Head of household", "Sara Example", "Needed for a new household (or a member row whose relation is 'head')."),
    ("Phone", "0555 000 00 01", "A household already recorded under this head name and phone is reused."),
    ("Community", "Example community", ""),
    ("City", "Example city", ""),
    ("Region", "Centre", "The needs map counts by region."),
    ("Visit date", "15.11.2026", "DD.MM.YYYY"),
    ("Consent", "yes", "yes / no. Records without consent appear in the 'to be completed' list."),
    ("Marital status", "widowed", "married, widowed, divorced, separated, single"),
    ("Relation to children", "mother", "mother, father, grandparent, other relative, other"),
    ("Total members", "4", ""),
    ("Income sources", "daily work, relative support", "Separate several values with commas."),
    ("Housing type", "rent", "rent, owned, state free, free by relatives, other"),
    ("Monthly rent", "6500", "In the organization's currency, number only."),
    ("Interventions", "orphan sponsorship, monthly food, winter kit", "The list on the form; separate with commas."),
    (
        "Mother needs",
        "vocational training",
        "scholarship, vocational training, new business, business support, employment",
    ),
    ("Member name", "Sara Example", "One person per row. If empty, the row carries household data only."),
    ("Birth year", "1988", ""),
    ("Gender", "female", "female / male"),
    ("Relation", "head", "head, spouse, child, grandchild, parent, sibling, other relative, other"),
    ("School/work", "working", "in school, out of school, working, unemployed, homemaker…"),
)
TEMPLATE_SECOND_ROWS = (
    [
        "HHA-001",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "",
        "Lina Example",
        "2015",
        "female",
        "child",
        "in school",
    ],
)
TEMPLATE_NOTES_INTRO = (
    "How to fill it in",
    "Each row is one person; rows with the same 'Household code' form one household and its assessment. Writing the "
    "household's data on its first row is enough. Column names are free: when uploading, you choose on screen which "
    "column is which field. Delete the example rows and enter your own data. Do not pass real people's data around "
    "in a shared sheet; delete the file after uploading it.",
)
