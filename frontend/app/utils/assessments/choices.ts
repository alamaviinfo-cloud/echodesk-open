import type { AssessmentField, HiddenLevel, NeedKey } from "~/types/assessments";

/**
 * The household assessment's choice lists and sections, mirroring the backend's `apps/assessments/choices.py`
 * (keys are the API contract; labels are `assessments.choices.<set>.<key>`) and `apps/assessments/sensitive.py`
 * (each field's level: normal, sensitive, or one of the special groups identity, health and protection,
 * each behind its own permission). Never rename a key: the backend keeps them.
 */
export const CHOICES = {
  interview_place: ["home", "office", "other"],
  consent_by: ["head", "spouse", "other_adult", "guardian"],
  consent_language: ["ar", "en", "es", "fa", "fr", "ru", "tr", "uk", "other"],
  gender: ["female", "male"],
  marital: ["married", "widowed", "divorced", "separated", "single"],
  relation_to_children: ["mother", "father", "grandparent", "other_relative", "other"],
  education: ["none", "literate", "primary", "middle", "high", "vocational", "university", "postgraduate", "unknown"],
  literacy: ["yes", "no", "partly"],
  languages: ["ar", "en", "es", "fa", "fr", "ku", "ps", "ru", "so", "tr", "uk", "ur", "other"],
  yes_no_unknown: ["yes", "no", "unknown"],
  support_from: ["relatives", "neighbours", "community", "religious", "ngo", "other"],
  legal_status: [
    "citizen", "residence_permit", "temporary_protection", "international_protection_applicant", "unregistered", "other",
    "prefer_not_to_say",
  ],
  document_type: ["id_card", "residence_permit_card", "temporary_protection_id", "passport", "application_document", "none", "other"],
  income_sources: ["regular_job", "daily_work", "own_business", "relative_support", "state_aid", "ngo_aid", "no_income", "other"],
  income_band: ["none", "under_5000", "5000_10000", "10000_20000", "20000_30000", "over_30000"],
  other_aid: ["state_orphan_aid", "social_economic_support", "municipality", "other_foundation", "other"],
  housing_type: ["rent", "owned", "state_free", "free_by_relatives", "other"],
  heating: ["none", "stove", "natural_gas", "electric", "central", "other"],
  housing_problems: ["damp", "overcrowded", "eviction_risk", "poor_sanitation", "no_heating", "unsafe_building", "other"],
  meal_skipping: ["never", "sometimes", "often"],
  food_access: ["adequate", "partial", "insufficient"],
  health_access: ["good", "limited", "none"],
  wg: ["no_difficulty", "some_difficulty", "a_lot_of_difficulty", "cannot_do"],
  interventions: [
    "orphan_sponsorship", "education_support", "vocational_training", "income_project", "monthly_food", "hygiene_kit",
    "winter_kit", "health", "housing", "psychosocial", "livelihood",
  ],
  empowerment: ["scholarship", "vocational_training", "new_business", "business_support", "employment"],
  member_relation: ["head", "spouse", "child", "grandchild", "parent", "sibling", "other_relative", "other"],
  school_work: [
    "not_school_age", "in_school", "out_of_school", "university", "working", "unemployed", "homemaker", "retired", "unable", "other",
  ],
  round_status: ["planned", "active", "closed"],
  source: ["office", "field", "import"],
} as const;

export type ChoiceSet = keyof typeof CHOICES;

export const NEED_KEYS: readonly NeedKey[] = [
  "children_support", "mothers_livelihood", "monthly_food", "hygiene_winter", "services", "livelihood",
];

export const WG_FUNCTIONS = ["seeing", "hearing", "walking", "remembering", "self_care", "communicating"] as const;

/** Legal status values after which no document is kept (the backend drops the document fields too). */
export const DOCUMENT_HIDDEN_STATUSES: readonly string[] = ["", "prefer_not_to_say"];

export type FieldKind = "single" | "multi" | "int" | "money" | "date" | "text" | "textarea" | "bool";

export interface FieldDef {
  key: AssessmentField;
  kind: FieldKind;
  choices?: ChoiceSet;
  /** Shown only when this answer says so (e.g. "other" place, a shared legal status). */
  when?: (data: Record<string, unknown>) => boolean;
  /** A long list (languages): wrap the chips in more rows. */
  wide?: boolean;
}

export type SectionKey =
  | "visit" | "head" | "education" | "composition" | "members" | "migration" | "legal" | "support" | "income" | "other_aid"
  | "housing" | "food" | "health" | "observation" | "interventions" | "empowerment" | "protection";

export interface SectionDef {
  key: SectionKey;
  /** The section's level: what a viewer without it sees as "hidden". `members` is the roster editor. */
  level: "normal" | HiddenLevel;
  fields: FieldDef[];
}

const sharesDocument = (data: Record<string, unknown>) => !DOCUMENT_HIDDEN_STATUSES.includes(String(data.legal_status ?? ""));
const placeIsOther = (data: Record<string, unknown>) => data.interview_place === "other";

const single = (key: AssessmentField, choices: ChoiceSet, when?: FieldDef["when"]): FieldDef => ({ key, kind: "single", choices, when });
const multi = (key: AssessmentField, choices: ChoiceSet, wide = false): FieldDef => ({ key, kind: "multi", choices, wide });
const field = (key: AssessmentField, kind: FieldKind, when?: FieldDef["when"]): FieldDef => ({ key, kind, when });

/** The sections in order. The consent block is part of the visit; GPS and the signature are the phone's extras. */
export const SECTIONS: readonly SectionDef[] = [
  {
    key: "visit", level: "normal", fields: [
      field("visit_date", "date"), field("country", "text"), field("city", "text"), field("region", "text"),
      field("collector_name", "text"), single("interview_place", "interview_place"),
      field("interview_place_other", "text", placeIsOther), field("consent_given", "bool"), single("consent_by", "consent_by"),
      single("consent_language", "consent_language"), field("consent_text_version", "text"),
    ],
  },
  {
    key: "head", level: "sensitive", fields: [
      field("head_full_name", "text"), single("head_gender", "gender"), field("head_birth_year", "int"),
      single("head_marital_status", "marital"), single("head_relation_to_children", "relation_to_children"),
    ],
  },
  {
    key: "education", level: "normal", fields: [
      single("mother_education", "education"), single("father_education", "education"), single("literacy", "literacy"),
      multi("languages", "languages", true),
    ],
  },
  {
    key: "composition", level: "normal", fields: [
      field("total_members", "int"), field("adults", "int"), field("children_under_18", "int"), field("elderly_over_60", "int"),
      field("pregnant_or_lactating", "int"), field("members_with_disability", "int"), field("school_age_out_of_school", "int"),
    ],
  },
  { key: "members", level: "sensitive", fields: [] },
  {
    key: "migration", level: "identity", fields: [
      field("origin_country", "text"), field("origin_region", "text"), field("left_origin_on", "date"), field("arrived_on", "date"),
    ],
  },
  {
    key: "legal", level: "identity", fields: [
      single("legal_status", "legal_status"), single("document_type", "document_type", sharesDocument),
      field("document_number", "text", sharesDocument),
    ],
  },
  {
    key: "support", level: "normal", fields: [
      single("has_support_nearby", "yes_no_unknown"), multi("support_from", "support_from"), field("support_note", "text"),
    ],
  },
  {
    key: "income", level: "sensitive", fields: [
      multi("income_sources", "income_sources"), field("working_members", "int"), single("monthly_income_band", "income_band"),
      single("has_debt", "yes_no_unknown"),
    ],
  },
  { key: "other_aid", level: "sensitive", fields: [multi("other_aid", "other_aid"), field("other_aid_note", "textarea")] },
  {
    key: "housing", level: "normal", fields: [
      single("housing_type", "housing_type"), field("monthly_rent", "money"), field("rooms", "int"), single("heating", "heating"),
      multi("housing_problems", "housing_problems"),
    ],
  },
  { key: "food", level: "normal", fields: [single("meal_skipping", "meal_skipping"), single("food_access", "food_access")] },
  {
    key: "health", level: "health", fields: [
      single("chronic_illness", "yes_no_unknown"), single("healthcare_access", "health_access"),
      single("regular_medication", "yes_no_unknown"), ...WG_FUNCTIONS.map((name) => single(`wg_${name}` as AssessmentField, "wg")),
    ],
  },
  { key: "observation", level: "sensitive", fields: [field("observation", "textarea")] },
  { key: "interventions", level: "normal", fields: [multi("interventions", "interventions", true)] },
  {
    key: "empowerment", level: "normal", fields: [
      multi("mother_needs", "empowerment"), field("mother_vocational_field", "text"),
      multi("father_needs", "empowerment"), field("father_vocational_field", "text"),
    ],
  },
  { key: "protection", level: "protection", fields: [field("protection_concern", "bool")] },
];

export const sectionOf = (key: SectionKey): SectionDef => SECTIONS.find((section) => section.key === key)!;

/** Every field of the form (not the roster). */
export const ALL_FIELDS: readonly FieldDef[] = SECTIONS.flatMap((section) => section.fields);

/** The field is visible with these answers (its `when`, if any). */
export const fieldShown = (def: FieldDef, data: Record<string, unknown>) => !def.when || def.when(data);

/** Whether a viewer who cannot see `hidden` levels sees this section's values. */
export const sectionHidden = (section: SectionDef, hidden: readonly HiddenLevel[]) =>
  section.level !== "normal" && hidden.includes(section.level);
