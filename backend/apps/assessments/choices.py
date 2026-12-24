"""Choice lists of the household assessment. Keys are stable English words: the API contract with
the screens (labels are translated by key in the frontend) and the values an import accepts. Never rename a key;
add a new one."""

INTERVIEW_PLACES = ("home", "office", "other")
CONSENT_BY = ("head", "spouse", "other_adult", "guardian")
CONSENT_LANGUAGES = ("ar", "en", "es", "fa", "fr", "ru", "tr", "uk", "other")
GENDERS = ("female", "male")
MARITAL_STATUSES = ("married", "widowed", "divorced", "separated", "single")
RELATION_TO_CHILDREN = ("mother", "father", "grandparent", "other_relative", "other")
EDUCATION_LEVELS = (
    "none",
    "literate",
    "primary",
    "middle",
    "high",
    "vocational",
    "university",
    "postgraduate",
    "unknown",
)
LITERACY = ("yes", "no", "partly")
LANGUAGES = ("ar", "en", "es", "fa", "fr", "ku", "ps", "ru", "so", "tr", "uk", "ur", "other")
YES_NO_UNKNOWN = ("yes", "no", "unknown")
SUPPORT_FROM = ("relatives", "neighbours", "community", "religious", "ngo", "other")
LEGAL_STATUSES = (
    "citizen",
    "residence_permit",
    "temporary_protection",
    "international_protection_applicant",
    "unregistered",
    "other",
    "prefer_not_to_say",
)
DOCUMENT_TYPES = (
    "id_card",
    "residence_permit_card",
    "temporary_protection_id",
    "passport",
    "application_document",
    "none",
    "other",
)
INCOME_SOURCES = (
    "regular_job",
    "daily_work",
    "own_business",
    "relative_support",
    "state_aid",
    "ngo_aid",
    "no_income",
    "other",
)
# Monthly household income, in the organization's own currency.
INCOME_BANDS = ("none", "under_5000", "5000_10000", "10000_20000", "20000_30000", "over_30000")
OTHER_AID = ("state_orphan_aid", "social_economic_support", "municipality", "other_foundation", "other")
HOUSING_TYPES = ("rent", "owned", "state_free", "free_by_relatives", "other")
HEATING = ("none", "stove", "natural_gas", "electric", "central", "other")
HOUSING_PROBLEMS = ("damp", "overcrowded", "eviction_risk", "poor_sanitation", "no_heating", "unsafe_building", "other")
MEAL_SKIPPING = ("never", "sometimes", "often")
FOOD_ACCESS = ("adequate", "partial", "insufficient")
HEALTH_ACCESS = ("good", "limited", "none")
# Washington Group short set: the household's member with the most difficulty, per function.
WG_ANSWERS = ("no_difficulty", "some_difficulty", "a_lot_of_difficulty", "cannot_do")
WG_FUNCTIONS = ("seeing", "hearing", "walking", "remembering", "self_care", "communicating")
INTERVENTIONS = (
    "orphan_sponsorship",
    "education_support",
    "vocational_training",
    "income_project",
    "monthly_food",
    "hygiene_kit",
    "winter_kit",
    "health",
    "housing",
    "psychosocial",
    "livelihood",
)
EMPOWERMENT_NEEDS = ("scholarship", "vocational_training", "new_business", "business_support", "employment")
MEMBER_RELATIONS = ("head", "spouse", "child", "grandchild", "parent", "sibling", "other_relative", "other")
SCHOOL_WORK = (
    "not_school_age",
    "in_school",
    "out_of_school",
    "university",
    "working",
    "unemployed",
    "homemaker",
    "retired",
    "unable",
    "other",
)

ROUND_STATUSES = ("planned", "active", "closed")
SOURCES = ("office", "field", "import")

# Multi-choice fields of the assessment and their allowed values (validation + import).
MULTI_CHOICES = {
    "languages": LANGUAGES,
    "support_from": SUPPORT_FROM,
    "income_sources": INCOME_SOURCES,
    "other_aid": OTHER_AID,
    "housing_problems": HOUSING_PROBLEMS,
    "interventions": INTERVENTIONS,
    "mother_needs": EMPOWERMENT_NEEDS,
    "father_needs": EMPOWERMENT_NEEDS,
}

SINGLE_CHOICES = {
    "interview_place": INTERVIEW_PLACES,
    "consent_by": CONSENT_BY,
    "consent_language": CONSENT_LANGUAGES,
    "head_gender": GENDERS,
    "head_marital_status": MARITAL_STATUSES,
    "head_relation_to_children": RELATION_TO_CHILDREN,
    "mother_education": EDUCATION_LEVELS,
    "father_education": EDUCATION_LEVELS,
    "literacy": LITERACY,
    "has_support_nearby": YES_NO_UNKNOWN,
    "legal_status": LEGAL_STATUSES,
    "document_type": DOCUMENT_TYPES,
    "monthly_income_band": INCOME_BANDS,
    "has_debt": YES_NO_UNKNOWN,
    "housing_type": HOUSING_TYPES,
    "heating": HEATING,
    "meal_skipping": MEAL_SKIPPING,
    "food_access": FOOD_ACCESS,
    "chronic_illness": YES_NO_UNKNOWN,
    "healthcare_access": HEALTH_ACCESS,
    "regular_medication": YES_NO_UNKNOWN,
    **{f"wg_{name}": WG_ANSWERS for name in WG_FUNCTIONS},
}

MEMBER_CHOICES = {"gender": GENDERS, "relation": MEMBER_RELATIONS, "school_work": SCHOOL_WORK}
