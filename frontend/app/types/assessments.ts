/**
 * Household needs assessment: the shapes of the backend's `api/assessments`. Choice values are the backend's keys (`utils/assessments/choices.ts`);
 * dates are ISO strings, money and coordinates come back as decimal strings.
 */
import type { ImportIssue, ImportPreviewBase } from "~/types/import";

export type RoundStatus = "planned" | "active" | "closed";
export type AssessmentSource = "office" | "field" | "import";
/** A level a viewer may not see: sensitive, or one of the three special-category groups, each with its own permission. */
export type HiddenLevel = "sensitive" | "identity" | "health" | "protection";
export type MatchStatus = "linked" | "created" | "review";
export type NeedKey = "children_support" | "mothers_livelihood" | "monthly_food" | "hygiene_winter" | "services" | "livelihood";

export interface AssessmentRound {
  id: string;
  name: string;
  code_prefix: string;
  last_number: number;
  country: string;
  region: string;
  starts_on: string | null;
  ends_on: string | null;
  status: RoundStatus;
  description: string;
  targets: Partial<Record<NeedKey, number>>;
  households: number;
  assessments: number;
  created_at: string;
}

export interface RoundIn {
  name: string;
  code_prefix?: string;
  country: string;
  region: string;
  starts_on: string | null;
  ends_on: string | null;
  status: RoundStatus;
  description: string;
  targets: Partial<Record<NeedKey, number>>;
}

/** The assessment's own fields (backend `AssessmentData`). */
export interface AssessmentData {
  visit_date: string | null;
  country: string;
  city: string;
  region: string;
  collector_name: string;
  interview_place: string;
  interview_place_other: string;
  consent_given: boolean;
  consent_by: string;
  consent_language: string;
  consent_text_version: string;
  latitude: string | number | null;
  longitude: string | number | null;
  gps_accuracy: number | null;
  head_full_name: string;
  head_gender: string;
  head_birth_year: number | null;
  head_marital_status: string;
  head_relation_to_children: string;
  mother_education: string;
  father_education: string;
  literacy: string;
  languages: string[];
  total_members: number | null;
  adults: number | null;
  children_under_18: number | null;
  elderly_over_60: number | null;
  pregnant_or_lactating: number | null;
  members_with_disability: number | null;
  school_age_out_of_school: number | null;
  origin_country: string;
  origin_region: string;
  left_origin_on: string | null;
  arrived_on: string | null;
  legal_status: string;
  document_type: string;
  document_number: string;
  has_support_nearby: string;
  support_from: string[];
  support_note: string;
  income_sources: string[];
  working_members: number | null;
  monthly_income_band: string;
  has_debt: string;
  other_aid: string[];
  other_aid_note: string;
  housing_type: string;
  monthly_rent: string | number | null;
  rooms: number | null;
  heating: string;
  housing_problems: string[];
  meal_skipping: string;
  food_access: string;
  chronic_illness: string;
  healthcare_access: string;
  regular_medication: string;
  wg_seeing: string;
  wg_hearing: string;
  wg_walking: string;
  wg_remembering: string;
  wg_self_care: string;
  wg_communicating: string;
  observation: string;
  interventions: string[];
  mother_needs: string[];
  mother_vocational_field: string;
  father_needs: string[];
  father_vocational_field: string;
  protection_concern: boolean;
}

export type AssessmentField = keyof AssessmentData;

export interface NewHousehold {
  head_name: string;
  phone: string;
  address: string;
  community: string;
  district: string;
  city: string;
  country: string;
}

export interface MemberIn {
  beneficiary_id?: string | null;
  create_new?: boolean;
  /** The row of the version this one replaces that this row was filled from; for a row that names no person. */
  previous_member_id?: string | null;
  given_name: string;
  family_name: string;
  birth_year: number | null;
  gender: string;
  relation: string;
  school_work: string;
  needs: string[];
  vocational_field: string;
}

export interface AssessmentIn extends Partial<AssessmentData> {
  round_id: string;
  household_id?: string;
  household?: NewHousehold;
  based_on_id?: string;
  members: MemberIn[];
  consent_signature_data?: string;
  legacy_code?: string;
}

/** One item of `POST /assessments/sync` (a phone submission; `client_uuid` is kept across retries). */
export interface AssessmentSyncItem extends AssessmentIn {
  client_uuid: string;
  submitted_at: string;
}

/**
 * One item's answer: "retry" = the server could not take it just now (keep it queued); `warning`
 * "possible_duplicate_household" = saved as a new household although a similar one exists (the office checks it).
 */
export interface AssessmentSyncResult {
  client_uuid: string | null;
  status: "created" | "duplicate" | "rejected" | "retry";
  id?: string;
  code?: string;
  error?: string;
  warning?: "possible_duplicate_household";
}

export interface AssessmentHouseholdRef {
  id: string;
  code: string;
  head_name: string;
  community: string;
  city: string;
  district: string;
}

export interface AssessmentRoundRef {
  id: string;
  name: string;
  code_prefix: string;
}

/** A person a roster row in review may be (sent only to `assessments.view_sensitive` readers). */
export interface AssessmentCandidate {
  id: string;
  given_name: string;
  family_name: string;
  birth_year: number | null;
}

export interface AssessmentMember {
  id: string;
  position: number;
  beneficiary_id: string | null;
  /** null: which person this row is, is not told (`links_hidden`). */
  match_status: MatchStatus | null;
  candidate_ids: string[];
  candidates?: AssessmentCandidate[];
  needs: string[];
  given_name: string;
  family_name: string;
  birth_year: number | null;
  gender: string;
  relation: string;
  school_work: string;
  vocational_field: string;
}

export interface AssessmentVersionRow {
  id: string;
  version: number;
  code: string;
  visit_date: string | null;
  created_at: string;
  is_latest: boolean;
  source: AssessmentSource;
}

/** A list row (`_summary`): no special fields; the head's name only for sensitive readers. */
export interface AssessmentSummary {
  id: string;
  code: string;
  version: number;
  is_latest: boolean;
  source: AssessmentSource;
  legacy_code: string;
  round: AssessmentRoundRef;
  household: AssessmentHouseholdRef;
  visit_date: string | null;
  country: string;
  city: string;
  region: string;
  consent_given: boolean;
  interventions: string[];
  total_members: number | null;
  /** Roster rows entered for the household; the list falls back to it when the total was left empty. */
  member_count?: number | null;
  children_under_18: number | null;
  head_full_name: string;
  review_count: number;
  /** Saved as a new household although a similar one exists (same phone or same head) — the office checks it. */
  possible_duplicate: boolean;
  created_at: string;
}

/** A registered household this one may be (codes only; ids and codes are level A). */
export interface AssessmentHouseholdCandidate {
  id: string;
  code: string;
}

/** The detail (`serialize`): every field, blanked per viewer; `hidden` names the levels this viewer cannot see. */
export interface AssessmentDetail extends AssessmentData {
  id: string;
  code: string;
  version: number;
  is_latest: boolean;
  previous_id: string | null;
  source: AssessmentSource;
  legacy_code: string;
  round: AssessmentRoundRef;
  household: AssessmentHouseholdRef;
  collector_id: string | null;
  created_at: string;
  consent_signature_url: string;
  /** Child files are in use and closed to this reader: no row says which person of the register it is. */
  links_hidden?: boolean;
  hidden: HiddenLevel[];
  members: AssessmentMember[];
  review_count: number;
  /** Households of the organization this new household may duplicate (empty when none or not a new household). */
  possible_duplicates: AssessmentHouseholdCandidate[];
  versions?: AssessmentVersionRow[];
}

export interface AssessmentPage {
  count: number;
  page: number;
  page_size: number;
  results: AssessmentSummary[];
}

/** The household page's section: list rows only (no special field; opening it logs nothing). */
export interface HouseholdAssessments {
  latest: (AssessmentSummary & { member_count: number }) | null;
  versions: AssessmentSummary[];
}

export interface AssessmentListFilters {
  round_id?: string;
  household_id?: string;
  q?: string;
  region?: string;
  community?: string;
  source?: string;
  intervention?: string;
  consent_missing?: boolean;
  needs_review?: boolean;
  page?: number;
}

// ── needs map ──

export interface NeedBucket {
  name: string;
  households: number;
  people: number;
}

export interface NeedFilterSummary {
  key: NeedKey;
  unit: "people" | "households";
  households: number;
  people: number;
  count: number;
  target: number | null;
  by_region: NeedBucket[];
  by_community: NeedBucket[];
  sub: Record<string, number>;
}

export interface NeedsSummary {
  round_id: string | null;
  filters: NeedFilterSummary[];
  assessed_households: number;
}

export interface NeedPerson {
  member_id: string;
  beneficiary_id: string | null;
  name: string;
  age: number | null;
  /** null: which person this row is, is not told (`links_hidden`). */
  match_status: MatchStatus | null;
}

export interface NeedHousehold {
  assessment_id: string;
  code: string;
  household_id: string;
  household_code: string;
  head_name: string;
  region: string;
  community: string;
  tags: string[];
  people: NeedPerson[];
}

export interface NeedsList {
  key: NeedKey;
  households: number;
  people: number;
  names_hidden: boolean;
  /** Child files are in use and closed to this reader: no row says which person of the register it is. */
  links_hidden?: boolean;
  results: NeedHousehold[];
}

// ── table import ──

export interface ImportProblem extends ImportIssue {
  row: number;
}

export interface ImportHousehold {
  ref: string;
  rows: number[];
  members: number;
  head_name: string;
  existing_household: boolean;
  skip: boolean;
  errors: ImportProblem[];
  warnings: ImportProblem[];
  /** Commit only. */
  result?: "created" | "failed" | "skipped";
  code?: string;
  assessment_id?: string;
  review?: number;
}

export interface ImportSummary {
  households: number;
  rows: number;
  people: number;
  errors: number;
  skipped: number;
  existing_households: number;
  created?: number;
  failed?: number;
  review?: number;
}

export interface ImportPreview extends ImportPreviewBase {
  households: ImportHousehold[];
  summary: ImportSummary;
}

export interface ImportCommit {
  dry_run: boolean;
  import_id: string | null;
  request_id: string | null;
  summary: ImportSummary;
  households: ImportHousehold[];
}

export interface ImportRecord {
  id: string;
  round_id: string | null;
  round_code: string;
  file_name: string;
  status: "completed" | "partial" | "rolled_back";
  households: number;
  people: number;
  assessments: number;
  row_count: number;
  error_count: number;
  created_at: string;
  rolled_back_at: string | null;
}

export interface RollbackOut {
  id: string;
  assessments: number;
  people: number;
  households: number;
}
