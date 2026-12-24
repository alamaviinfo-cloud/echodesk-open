// Public application forms: mirrors backend api/applications/schemas.py.

export type ApplicationKind = "volunteer" | "beneficiary";
export type ApplicationFieldType =
  | "text" | "long_text" | "email" | "phone" | "number" | "date" | "select" | "multi_select" | "yes_no" | "file";
export type ApplicationStatus = "new" | "accepted" | "rejected" | "duplicate";
/** The languages a form can be read in (its own one first). Arabic pages are right to left. */
export type ApplicationLanguage = "tr" | "en" | "ar";
export const APPLICATION_LANGUAGES: readonly ApplicationLanguage[] = ["tr", "en", "ar"];

/** A question in another language: `options` are the labels of the question's options, in their order and count. */
export interface FieldTranslation {
  label?: string;
  help_text?: string;
  options?: string[];
}

/** The form's texts in another language. */
export interface FormTranslation {
  title?: string;
  intro?: string;
  thank_you_text?: string;
  consent_text?: string;
}
export type ApplicationPublicStatus = "received" | "accepted" | "closed";

export interface ApplicationFormField {
  id: string;
  maps_to: string;
  label: string;
  help_text: string;
  field_type: ApplicationFieldType;
  options: string[];
  required: boolean;
  is_sensitive: boolean;
  /** Effective sensitivity: standard fields follow the record's own rules. */
  sensitive: boolean;
  /** Standard fields the record can't exist without (always on, always required). */
  locked: boolean;
  /** The other languages of the form (fixed choices of a standard field carry labels in every language). */
  translations?: Partial<Record<ApplicationLanguage, FieldTranslation>>;
}

export interface ApplicationForm {
  id: string;
  kind: ApplicationKind;
  /** The language of the texts below (title, intro, … and each question's wording). */
  language?: ApplicationLanguage;
  translations?: Partial<Record<ApplicationLanguage, FormTranslation>>;
  title: string;
  intro: string;
  thank_you_text: string;
  consent_text: string;
  is_active: boolean;
  public_token: string;
  volunteer_role_id: string | null;
  volunteer_role_name: string;
  team_id: string | null;
  team_name: string;
  notify_user_ids: string[];
  fields: ApplicationFormField[];
  counts: { new: number; duplicate: number; total: number };
  created_at: string;
  updated_at: string;
}

/** A ready-made form: `POST …/application-forms` with `template` makes one. */
export interface ApplicationFormTemplate {
  key: string;
  kind: ApplicationKind;
  title: Partial<Record<ApplicationLanguage, string>>;
  question_count: number;
}

export interface ApplicationCatalogField {
  key: string;
  field_type: ApplicationFieldType;
  choices: string[];
  sensitive: boolean;
  locked: boolean;
}

export interface ApplicationCatalog {
  kind: ApplicationKind;
  fields: ApplicationCatalogField[];
  default_fields: { key: string; required: boolean }[];
  default_consent_text: string;
  default_thank_you_text: string;
}

export interface ApplicationRecordRef {
  type: ApplicationKind;
  id: string;
  code: string;
  name: string;
  status: string;
  household_id?: string | null;
  available: boolean;
}

export interface ApplicationFileValue {
  file_id: string;
  name: string;
}

export interface ApplicationAnswer {
  field_id: string;
  label: string;
  field_type: ApplicationFieldType;
  maps_to: string;
  sensitive: boolean;
  value: string | number | boolean | string[] | ApplicationFileValue[] | null;
  on_record: boolean;
  hidden: boolean;
}

export interface ApplicationFile {
  field_id: string;
  label: string;
  file_id: string | null;
  name: string;
  size: number | null;
  mime_type: string;
  download_url: string;
  hidden: boolean;
}

export interface ApplicationRow {
  id: string;
  kind: ApplicationKind;
  form_id: string | null;
  form_title: string;
  reference_code: string;
  applicant_name: string;
  contact_email: string;
  contact_phone: string;
  contact_hidden: boolean;
  status: ApplicationStatus;
  created_record: boolean;
  duplicate_reason: string;
  record: ApplicationRecordRef | null;
  file_count: number;
  /** The language the applicant read the form in ("" = the form's own). */
  language?: string;
  /** Staff asked the applicant for documents and are waiting for them. */
  documents_requested?: boolean;
  created_at: string;
  reviewed_at: string | null;
}

export interface ApplicationDetail extends ApplicationRow {
  answers: ApplicationAnswer[];
  files: ApplicationFile[];
  /** What staff asked the applicant to send ("" = nothing outstanding), and when. */
  missing_documents?: string;
  missing_documents_at?: string | null;
  review_note: string;
  reviewed_by_name: string;
  consent_at: string;
  consent_text: string;
}

export interface ApplicationPage {
  count: number;
  results: ApplicationRow[];
}

// ── Public ──

export interface PublicApplicationField {
  id: string;
  label: string;
  help_text: string;
  field_type: ApplicationFieldType;
  /** The values an answer holds… */
  options: string[];
  /** …and what the applicant reads for each, in the form's language (same order). */
  option_labels?: string[];
  required: boolean;
  maps_to: string;
}

export interface PublicApplicationForm {
  kind: ApplicationKind;
  /** The language of the texts below, and the languages the form can be read in (its own first). */
  language?: string;
  languages?: string[];
  title: string;
  intro: string;
  consent_text: string;
  charity_name: string;
  charity_logo_url: string;
  charity_privacy_url: string;
  charity_color?: string;
  fields: PublicApplicationField[];
  ticket: string;
  limits: { max_file_mb: number; max_files: number; accepted_types: string[] };
}

export interface PublicApplicationResult {
  reference_code: string;
  thank_you_text: string;
  status_contact: "phone" | "email" | "";
}

export interface PublicApplicationStatus {
  status: ApplicationPublicStatus;
  charity_name: string;
  charity_logo_url: string;
  submitted_on: string;
}

/** A value the applicant gives: text, number, yes/no, choices, or picked files. */
export type ApplyAnswer = string | boolean | null | string[] | File[];
