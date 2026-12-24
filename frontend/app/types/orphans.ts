/**
 * Child files (orphans): the shapes of backend `api/orphans` (serialize.py, schemas.py, importing.py). Identity and
 * health never come with a file: they open through their own POST routes and live only in a component's memory.
 */
import type { ImportFieldInfo, ImportIssue, ImportPreviewBase } from "~/types/import";
import type { OrphanDecision, OrphanScoreSummary, ScoreCriterion } from "~/types/orphanWorkflow";

export type OrphanStatus =
  | "candidate"
  | "in_verification"
  | "awaiting_decision"
  | "not_eligible"
  | "active"
  | "suspended"
  | "exited";
export type ParentStatus = "alive" | "deceased" | "missing" | "detained" | "abandoned" | "unknown";
export type OrphanClass = "paternal" | "maternal" | "double" | "father_missing" | "both_missing" | "abandoned" | "none";
export type OrphanGender = "male" | "female" | "other" | "";
export type LossCause = "illness" | "accident" | "war" | "disaster" | "other" | "unknown";
export type Evidence = "document" | "caregiver_declaration" | "witnesses" | "partner_confirmation" | "home_visit" | "none";
export type Verification = "unverified" | "pending" | "verified" | "rejected";
export type LivesWith =
  | "mother"
  | "father"
  | "grandparent"
  | "uncle_aunt"
  | "sibling"
  | "other_relative"
  | "non_relative"
  | "institution";
export type LegalRepresentative = "custodial_parent" | "court_guardian" | "de_facto_caregiver";
export type CaregiverWork = "regular" | "daily" | "self_employed" | "unemployed" | "homemaker" | "retired" | "other";
export type SchoolType = "preschool" | "primary" | "middle" | "high" | "vocational" | "religious" | "university" | "other";
export type NotAttendingReason = "too_young" | "cost" | "work" | "distance" | "documents" | "disability" | "language" | "other";
export type Attendance = "regular" | "irregular" | "rare";
export type Performance = "above" | "average" | "below";
export type ExitRoute = "age_limit" | "scholarship" | "self_sufficient" | "other";
export type GeneralHealth = "good" | "fair" | "poor";
export type Vaccination = "complete" | "incomplete" | "unknown";
export type FunctionDomain = "seeing" | "hearing" | "walking" | "remembering" | "self_care" | "communicating";
export type FunctionLevel = "no_difficulty" | "some" | "a_lot" | "cannot";
export type OrphanDocumentType =
  | "death_certificate"
  | "birth_certificate"
  | "guardianship"
  | "caregiver_id"
  | "student_certificate"
  | "report_card"
  | "health_report"
  | "income_proof"
  | "bank_account";
export type DocumentProblem = "" | "missing" | "expired" | "expiring";
export type MediaKind = "id_photo" | "drawing" | "hands" | "from_behind" | "from_afar";
export type ConsentPurpose = "registration" | "image_use" | "transfer_abroad";
export type ConsentMethod = "signature" | "thumbprint" | "verbal_witness";
export type ChildAssent = "given" | "refused" | "informed" | "not_asked";
export type AssentWarning = "" | "age_unknown" | "age_estimated";
export type StepUpMethod = "password" | "two_factor" | "sign_in" | "unavailable";

export interface PersonRef {
  id: string;
  name: string;
}

// ── list ──

/** A row of the list. */
export interface OrphanRow {
  id: string;
  file_number: string;
  legacy_code: string;
  child_id: string;
  household_id: string;
  household_code: string;
  first_name: string;
  last_name: string;
  full_name: string;
  gender: OrphanGender;
  birth_date: string | null;
  birth_date_estimated: boolean;
  age: number | null;
  /** The age comes from a roster's birth year alone (no birth date): shown as "~8". */
  age_estimated?: boolean;
  community: string;
  country: string;
  city: string;
  /** Who supplied the list the file came from, and for which period. */
  source_partner: string;
  source_period: string;
  /** One label (`none` when the child fits no group). */
  orphan_class: OrphanClass;
  /** Every programme group the child is in (a double orphan: `paternal` and `double`); the list filter matches these. */
  classes: Exclude<OrphanClass, "none">[];
  /** Any of `classes` is one the organization takes in. */
  class_accepted: boolean;
  status: OrphanStatus;
  waiting_days: number | null;
  responsible_worker: PersonRef | null;
  next_visit_date: string | null;
  attends_school: boolean | null;
  /** Document problems + missing consents. */
  open_items: number | null;
  /** Accepted and active, but the support has not started yet. */
  on_waiting_list: boolean;
}

export interface OrphanPage {
  items: OrphanRow[];
  total: number;
  page: number;
}

/** The list's filters as the API takes them (`GET …/orphans`). */
export interface OrphanFilters {
  q?: string;
  orphan_class?: string[];
  status?: string[];
  gender?: string;
  age_min?: number | null;
  age_max?: number | null;
  community?: string;
  country?: string;
  /** The list source, exact (case aside). */
  source_partner?: string;
  source_period?: string;
  /** A user id, `me` or `none`. */
  worker?: string;
  missing_documents?: boolean | null;
  /** Only the children on the waiting list. */
  waiting?: boolean | null;
  /** `key:value` per custom single-choice, multiple-choice or yes/no field. */
  custom?: string[];
  ordering?: "file_number" | "-created_at" | "name" | "waiting" | "next_visit";
  page?: number;
  page_size?: number;
}

// ── detail ──

export interface OrphanSibling {
  id: string;
  file_number: string;
  full_name: string;
  age: number | null;
  age_estimated?: boolean;
  status: OrphanStatus;
}

export interface DocumentProblemRow {
  doc_type: OrphanDocumentType;
  problem: Exclude<DocumentProblem, "">;
  valid_until: string | null;
}

export interface OrphanCan {
  edit: boolean;
  identity: boolean;
  health: boolean;
  decide: boolean;
  settings: boolean;
}

export interface OrphanFileFields {
  legacy_code: string;
  birth_date_estimated: boolean;
  mother_tongue: string;
  languages: string[];
  father_name: string;
  father_status: ParentStatus;
  father_status_date: string | null;
  /** Only the year is known (set only while the date is empty). */
  father_status_year: number | null;
  father_cause: LossCause | "";
  father_evidence: Evidence | "";
  father_verification: Verification;
  mother_name: string;
  mother_status: ParentStatus;
  mother_status_date: string | null;
  /** Only the year is known (set only while the date is empty). */
  mother_status_year: number | null;
  mother_cause: LossCause | "";
  mother_evidence: Evidence | "";
  mother_verification: Verification;
  lives_with: LivesWith | "";
  caregiver_name: string;
  caregiver_relation: string;
  caregiver_birth_year: number | null;
  caregiver_phone: string;
  caregiver_work: CaregiverWork | "";
  legal_representative: LegalRepresentative | "";
  attends_school: boolean | null;
  not_attending_reason: NotAttendingReason | "";
  school_type: SchoolType | "";
  grade: string;
  attendance: Attendance | "";
  performance: Performance | "";
  extra_courses: string;
  school_costs: string;
  teacher_note: string;
  hobbies: string;
  favourite_subjects: string;
  dream: string;
  talents: string;
  own_words: string;
  status: OrphanStatus;
  status_reason: string;
  status_note: string;
  status_changed_at: string | null;
  intake_date: string | null;
  next_visit_date: string | null;
  planned_exit_date: string | null;
  planned_exit_route: ExitRoute | "";
  waiting_since: string | null;
}

export interface OrphanDetail extends OrphanRow, OrphanFileFields {
  fiqh_orphan: boolean | null;
  fiqh_note: string;
  father_missing_months: number | null;
  mother_missing_months: number | null;
  household_district: string;
  household_address: string;
  household_family_size: number | null;
  child_notes: string;
  siblings: OrphanSibling[];
  open_documents: DocumentProblemRow[];
  open_consents: ConsentPurpose[];
  created_at: string;
  updated_at: string;
  identity_hidden: true;
  health_hidden: true;
  can: OrphanCan;
  household_members: number;
  age_in_intake_range: boolean | null;
  /** The file's open four-eyes decision, if any. */
  pending_decision: OrphanDecision | null;
  /** The priority score in short (`scored: false` = no household assessment yet; it never guesses). */
  score: OrphanScoreSummary;
  /** The organization's own non-sensitive fields (`{key: value}`), the file's and the household's. */
  custom: CustomValues;
  household_custom: CustomValues;
  /** Keys of required fields still empty. */
  custom_missing: string[];
}

/** `POST …/{id}/identity` (step-up, logged). */
export interface OrphanIdentity {
  name_native: string;
  birthplace: string;
  nationality: string;
  id_document_type: string;
  id_number: string;
  school_name: string;
  beneficiary_national_id: string;
  beneficiary_document_type: string;
  /** The organization's sensitive fields open with the identity. */
  custom: CustomValues;
  household_custom: CustomValues;
}

/** `POST …/{id}/health` (logged). */
export interface OrphanHealth {
  general_health: GeneralHealth | "";
  chronic_illness: string;
  functioning: Partial<Record<FunctionDomain, FunctionLevel>>;
  height_cm: number | null;
  weight_kg: number | string | null;
  vaccination: Vaccination | "";
  medication: string;
  last_checkup: string | null;
  psychosocial_note: string;
  referrals: string;
  /** The caregiver's health (behind `orphans.health`, never in the care history). */
  caregiver_health: string;
}

// ── writing ──

export interface ChildInput {
  first_name: string;
  last_name?: string;
  gender?: OrphanGender;
  date_of_birth?: string | null;
}

export interface HouseholdInput {
  head_name: string;
  phone?: string;
  community?: string;
  country?: string;
  city?: string;
  district?: string;
  address?: string;
}

export type IdentityInput = Partial<Omit<OrphanIdentity, "beneficiary_national_id" | "beneficiary_document_type">>;
export type HealthInput = Partial<OrphanHealth>;

/** Every editable file field (only the sent ones change). Status has its own route. */
export type OrphanFileInput = Partial<
  Omit<OrphanFileFields, "status" | "status_reason" | "status_note" | "status_changed_at" | "waiting_since">
> & { responsible_worker_id?: string | null; on_waiting_list?: boolean };

export interface OrphanCreateInput extends OrphanFileInput {
  beneficiary_id?: string;
  child?: ChildInput;
  household_id?: string;
  household?: HouseholdInput;
  identity?: IdentityInput;
  health?: HealthInput;
  duplicates_confirmed?: boolean;
  /** One per create form, kept across its retries: the same key again by the same person answers 200 with the file the
   * first save made (nothing new is made); someone else's key → 409 `error.orphans.duplicate_key`. */
  client_uuid?: string;
}

export interface OrphanUpdateInput extends OrphanFileInput {
  child?: Partial<ChildInput>;
  identity?: IdentityInput;
  health?: HealthInput;
  care_change_reason?: string;
  custom?: CustomValues;
  household_custom?: CustomValues;
}

export interface StatusInput {
  status: OrphanStatus;
  reason: string;
  note: string;
}

export interface DuplicateCheckInput {
  household_id?: string;
  beneficiary_id?: string;
  first_name: string;
  last_name?: string;
  date_of_birth?: string | null;
  id_number?: string;
}

export interface DuplicateCandidate {
  beneficiary_id: string;
  orphan_id: string | null;
  file_number: string;
  full_name: string;
  birth_date: string | null;
  household_code: string;
  /** `id_number` · `household_birth_name` · `recent_entry` (the same person opened it in the last 15 minutes with the same
   * birth date and a similar name, also for a new household); `protected` stands for an ID number match the viewer may
   * not see. */
  by: string[];
}

// ── documents, images, consents ──

export interface OrphanDocument {
  doc_type: OrphanDocumentType;
  required: boolean;
  present: boolean;
  issued_on: string | null;
  valid_until: string | null;
  problem: DocumentProblem;
  verified: boolean;
  verified_by: PersonRef | null;
  verified_at: string | null;
  has_file: boolean;
  note: string;
  updated_at: string | null;
}

export interface DocumentInput {
  present?: boolean;
  issued_on?: string | null;
  valid_until?: string | null;
  verified?: boolean;
  note?: string;
}

export interface FileLink {
  url: string;
  content_type: string;
}

export interface OrphanMedia {
  id: string;
  kind: MediaKind;
  /** A per-viewer link (15–30 minutes). */
  url: string;
  content_type: string;
  captured_on: string | null;
  consent_id: string | null;
  expires_on: string | null;
  expired: boolean;
  approved: boolean;
  approved_by: PersonRef | null;
  approved_at: string | null;
  note: string;
  created_at: string;
}

export interface MediaUploadInput {
  file: File;
  kind: MediaKind;
  captured_on?: string | null;
  expires_on?: string | null;
  consent_id?: string | null;
  note?: string;
}

export interface MediaUpdateInput {
  captured_on?: string | null;
  expires_on?: string | null;
  consent_id?: string | null;
  approved?: boolean;
  note?: string;
}

export interface OrphanConsent {
  id: string;
  purpose: ConsentPurpose;
  given_by_type: LegalRepresentative;
  given_by_name: string;
  child_assent: ChildAssent;
  child_age_band: "" | "under_7" | "7_11" | "12_plus";
  method: ConsentMethod;
  witness_name: string;
  language: string;
  text_version: string;
  given_on: string;
  valid_until: string | null;
  withdrawn_at: string | null;
  withdrawal_reason: string;
  /** False after a refusal at any age, and from 12 unless the child agreed (`given`). */
  in_force: boolean;
  /** Why `child_age_band` may be wrong: no birth date when recorded, or an estimated one. */
  assent_warning: AssentWarning;
  recorded_by: PersonRef | null;
  created_at: string;
  /** The child turned 12 since a consent recorded without the child's assent; not in force until asked again. */
  reask?: boolean;
}

export interface ConsentInput {
  purpose: ConsentPurpose;
  given_by_type: LegalRepresentative;
  given_by_name?: string;
  child_assent?: ChildAssent;
  method: ConsentMethod;
  witness_name?: string;
  language?: string;
  text_version?: string;
  given_on: string;
  valid_until?: string | null;
}

// ── settings, books, open items ──

export interface OrphanSettings {
  accepted_classes: Exclude<OrphanClass, "none">[];
  intake_min_age: number;
  intake_max_age: number;
  exit_age: number;
  exit_at_school_year_end: boolean;
  school_year_end_month: number;
  school_year_end_day: number;
  fiqh_age_limit: number | null;
  fiqh_note: string;
  file_prefix: string;
  visit_interval_months: number;
  /** A weight per score criterion, 0–100 (0 = off); PUT merges. */
  score_weights: Record<ScoreCriterion, number>;
  waiting_points_per_month: number;
  waiting_points_max: number;
  reassessment_interval_months: number;
  next_file_number: number;
  updated_at: string | null;
}

export type SettingsInput = Partial<Omit<OrphanSettings, "next_file_number" | "updated_at">> & {
  clear_fiqh_age_limit?: boolean;
};

export interface OpenItem {
  id: string;
  file_number: string;
  full_name: string;
  status: OrphanStatus;
  responsible_worker: PersonRef | null;
  documents: DocumentProblemRow[];
  consents: ConsentPurpose[];
}

/** One field of the change book; identity, health, documents and images only as `hidden`. */
export interface ChangeField {
  field: string;
  before?: unknown;
  after?: unknown;
  hidden?: boolean;
  /** A person field (`responsible_worker`, kept as user ids): the people's names, null when the id is empty or gone. */
  before_name?: string | null;
  after_name?: string | null;
  /** A custom field's label now. */
  label?: string;
}

export interface OrphanHistory {
  changes: { action: string; fields: ChangeField[]; source: "manual" | "import"; by: PersonRef | null; at: string }[];
  care: { before: Record<string, unknown>; after: Record<string, unknown>; reason: string; by: PersonRef | null; at: string }[];
  status: { from_status: string; to_status: string; reason: string; note: string; by: PersonRef | null; at: string }[];
}

export type AccessAction = "identity" | "health" | "document" | "export_identity" | "id_lookup";

export interface AccessLogRow {
  id: string;
  orphan_id: string | null;
  file_number: string;
  user: PersonRef | null;
  action: AccessAction;
  detail: string;
  at: string;
}

export interface StepUpStatus {
  method: StepUpMethod;
  unlocked_until: string | null;
  minutes?: number;
}

export interface StepUpResult {
  method: StepUpMethod;
  expires_at: string;
}

// ── import ──

export interface ImportPreviewRow {
  row: number;
  values: Record<string, string | boolean>;
  /** Identity columns that had a value (never echoed). */
  hidden: string[];
  errors: ImportIssue[];
  warnings: ImportIssue[];
  duplicate: { source: "existing" | "file"; by: string[]; row?: number } | null;
  existing_household: boolean;
  /** What the row would do; `update`/`unchanged` only in update mode (a row naming an existing file). */
  action: "create" | "update" | "unchanged" | "duplicate" | "error";
  /** Update mode: the import keys whose values differ from the file. */
  changes: string[];
}

/** A field's `required` is the field list's flag, not the check: `missing_required` is (see `IMPORT_NEEDS`). */
export interface ImportPreview extends ImportPreviewBase<ImportFieldInfo & { label?: string }> {
  identity_allowed: boolean;
  on_existing: ExistingMode;
  rows: ImportPreviewRow[];
  summary: {
    total: number;
    valid: number;
    errors: number;
    duplicates_existing: number;
    duplicates_in_file: number;
    households: number;
    to_create: number;
    to_update: number;
    unchanged: number;
  };
}

/** skip: a row naming an existing file is a duplicate; update: it fills that file from its non-empty cells. */
export type ExistingMode = "skip" | "update";

export interface ImportOptions {
  dry_run: boolean;
  on_duplicate: "skip" | "create";
  on_existing: ExistingMode;
}

export interface ImportResultRow {
  row: number;
  result: "created" | "updated" | "unchanged" | "skipped" | "failed";
  name: string;
  /** An updated row: the import keys it changed. */
  fields?: string[];
  /** A created row comes without it. */
  errors?: ImportIssue[];
  /** A created row only: `status_needs_decision` when the legacy status was not kept (no `orphans.decide`). */
  warnings?: ImportIssue[];
  duplicate?: { source: "existing" | "file"; by: string[]; row?: number } | null;
  orphan_id?: string;
  file_number?: string;
}

export interface ImportResult {
  created: number;
  updated: number;
  unchanged: number;
  on_existing: ExistingMode;
  skipped: number;
  failed: number;
  total: number;
  dry_run: boolean;
  import_id: string | null;
  open_items: number;
  rows: ImportResultRow[];
}

export interface ImportBatch {
  id: string;
  file_name: string;
  total: number;
  created: number;
  skipped: number;
  failed: number;
  updated: number;
  unchanged: number;
  state: "done" | "rolled_back";
  /** False for an update batch that wrote identity values (their earlier values are not kept). */
  rollbackable: boolean;
  created_by: PersonRef | null;
  created_at: string;
  rolled_back_at: string | null;
}

/** `GET /charities/{id}/households` (beneficiaries module) as the create flow reads it. */
export interface HouseholdOption {
  id: string;
  code: string;
  head_name: string;
  community: string;
  country: string;
  city: string;
  member_count: number;
}

export interface HouseholdMember {
  id: string;
  full_name: string;
  first_name: string;
  last_name: string;
  gender: string;
  date_of_birth: string | null;
  age: number | null;
  /** The age comes from a roster's birth year alone (no birth date): shown as "~3". */
  age_estimated?: boolean;
  relation: string;
  /** The household head (the beneficiaries roster's `is_head`): a parent or caregiver, never offered as the child. */
  is_head?: boolean;
}

// ── the organization's own fields (`…/orphans/custom-fields`) ──

export type CustomFieldType = "text" | "long_text" | "number" | "date" | "select" | "multi_select" | "yes_no";
export type CustomFieldTarget = "file" | "household";
export type CustomValue = string | number | boolean | string[] | null;
export type CustomValues = Record<string, CustomValue>;

export interface OrphanCustomField {
  id: string;
  key: string;
  /** The import column: `custom.<key>` or `household_custom.<key>`. */
  column: string;
  label: string;
  target: CustomFieldTarget;
  field_type: CustomFieldType;
  options: string[];
  required: boolean;
  sensitive: boolean;
  sort_order: number;
  section: string;
  help_text: string;
  retired: boolean;
  retired_at: string | null;
  value_count?: number;
}

export interface CustomFieldInput {
  label: string;
  key?: string;
  target?: CustomFieldTarget;
  field_type?: CustomFieldType;
  options?: string[];
  required?: boolean;
  sensitive?: boolean;
  section?: string;
  help_text?: string;
}

export type CustomFieldPatch = Partial<Omit<CustomFieldInput, "key" | "target">> & { retired?: boolean; sort_order?: number };

