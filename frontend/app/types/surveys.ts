/**
 * Surveys: the shapes of the backend's `api/surveys`. Texts are per language
 * (`LocalizedText`); a survey's definition (sections + questions) is stored per version.
 */

export type SurveyLang = "tr" | "en" | "ar";
export type LocalizedText = Partial<Record<SurveyLang, string>>;

export type QuestionType =
  | "short_text" | "long_text" | "number" | "single_choice" | "multiple_choice" | "dropdown"
  | "rating" | "likert" | "yes_no" | "date" | "gps" | "photo" | "signature";

export type ConditionOp =
  | "equals" | "not_equals" | "in" | "not_in" | "contains" | "gt" | "gte" | "lt" | "lte" | "answered" | "not_answered";

export type ConditionValue = string | number | boolean | string[] | null;

export interface SimpleCondition {
  question: string;
  op: ConditionOp;
  value?: ConditionValue;
}
export type Condition = SimpleCondition | { all: SimpleCondition[] } | { any: SimpleCondition[] };

export interface SurveyOption {
  value: string;
  label: LocalizedText;
}

export interface SurveyQuestion {
  key: string;
  type: QuestionType;
  text: LocalizedText;
  help: LocalizedText;
  required: boolean;
  sensitive: boolean;
  show_if: Condition | null;
  options: SurveyOption[];
  min: number | null;
  max: number | null;
  integer: boolean;
  scale_min: number;
  scale_max: number;
  min_label: LocalizedText;
  max_label: LocalizedText;
}

export interface SurveySection {
  key: string;
  title: LocalizedText;
  description: LocalizedText;
  show_if: Condition | null;
  questions: SurveyQuestion[];
}

export interface SurveyDefinition {
  sections: SurveySection[];
}

export type SurveyStatus = "draft" | "open" | "closed";
export type SurveyPurpose = "needs_assessment" | "satisfaction" | "pdm" | "internal" | "other";
export type SurveyTemplate = "blank" | "needs_assessment" | "satisfaction" | "pdm" | "staff";
export type SurveyChannel = "internal" | "field" | "public";

export interface SurveyVersionOut {
  id: string;
  number: number;
  definition: SurveyDefinition;
  created_at: string;
  response_count: number;
}

export interface NamedRef {
  id: string;
  name: string;
}
export interface SurveyOut {
  id: string;
  title: LocalizedText;
  description: LocalizedText;
  thank_you: LocalizedText;
  consent_text: LocalizedText;
  purpose: SurveyPurpose;
  status: SurveyStatus;
  languages: SurveyLang[];
  default_language: SurveyLang;
  internal_enabled: boolean;
  audience_role_ids: string[];
  audience_team_ids: string[];
  field_enabled: boolean;
  collectors: NamedRef[];
  public_enabled: boolean;
  /** "" for people without `surveys.manage`. */
  public_token: string;
  anonymous: boolean;
  one_response_per_person: boolean;
  link_beneficiary: boolean;
  opens_at: string | null;
  closes_at: string | null;
  retention_days: number | null;
  version: SurveyVersionOut;
  versions: Omit<SurveyVersionOut, "definition">[];
  response_count: number;
  last_response_at: string | null;
  created_at: string;
  updated_at: string;
  created_by_name: string;
}

export interface SurveyListItem {
  id: string;
  title: LocalizedText;
  purpose: SurveyPurpose;
  status: SurveyStatus;
  languages: SurveyLang[];
  default_language: SurveyLang;
  internal_enabled: boolean;
  field_enabled: boolean;
  public_enabled: boolean;
  response_count: number;
  last_response_at: string | null;
  version_number: number;
  created_at: string;
}

/** PATCH /surveys/{id}: any subset. */
export interface SurveySettingsPatch {
  title?: LocalizedText;
  description?: LocalizedText;
  thank_you?: LocalizedText;
  consent_text?: LocalizedText;
  purpose?: SurveyPurpose;
  internal_enabled?: boolean;
  audience_role_ids?: string[];
  audience_team_ids?: string[];
  field_enabled?: boolean;
  collector_ids?: string[];
  public_enabled?: boolean;
  anonymous?: boolean;
  one_response_per_person?: boolean;
  link_beneficiary?: boolean;
  opens_at?: string | null;
  closes_at?: string | null;
  retention_days?: number | null;
}

/** Query filters shared by results, the response table and the export. */
export interface SurveyFilters {
  version?: number | null;
  date_from?: string;
  date_to?: string;
  collector_id?: string;
  location?: string;
  channel?: SurveyChannel | "";
}

export interface QuestionResult {
  key: string;
  type: QuestionType;
  text: LocalizedText;
  section_key: string;
  sensitive: boolean;
  removed: boolean;
  answered: number;
  hidden: boolean;
  options: (SurveyOption & { count: number })[];
  stats: { count: number; mean: number | null; min: number | null; max: number | null; median: number | null } | null;
  distribution: { value: number; count: number }[];
  texts: { response_id: string; value: string; submitted_at: string }[];
  dates: { min: string | null; max: string | null } | null;
  points: { lat: number; lng: number; response_id: string }[];
  media_count: number;
}

export interface ResultsOut {
  total: number;
  by_channel: Record<SurveyChannel, number>;
  by_day: { date: string; count: number }[];
  versions: { id: string; number: number; response_count: number }[];
  filter_options: { collectors: NamedRef[]; locations: string[] };
  questions: QuestionResult[];
}

export interface MediaAnswerOut {
  media_id: string;
  url: string;
  mime: string;
}

export interface ResponseRow {
  id: string;
  version_number: number;
  channel: SurveyChannel;
  submitted_at: string;
  received_at: string;
  language: SurveyLang;
  collector: NamedRef | null;
  respondent: NamedRef | null;
  beneficiary: NamedRef | null;
  household: NamedRef | null;
  location_label: string;
  latitude: number | null;
  longitude: number | null;
  answers: Record<string, unknown>;
}

export interface ResponseColumn {
  key: string;
  type: QuestionType;
  text: LocalizedText;
  sensitive: boolean;
}

export interface ResponsePage {
  items: ResponseRow[];
  total: number;
  columns: ResponseColumn[];
}

export interface ResponseDetail extends ResponseRow {
  definition: SurveyDefinition;
}

export interface RecordResponseItem {
  id: string;
  survey_id: string;
  survey_title: LocalizedText;
  default_language: SurveyLang;
  version_number: number;
  channel: string;
  submitted_at: string;
  collector_name: string;
  preview: { key: string; text: LocalizedText; value: unknown }[];
}

export interface RecordResponsePage {
  items: RecordResponseItem[];
  total: number;
}

/** What one person may answer (internal) or collect (field). */
export interface CollectSurvey {
  id: string;
  title: LocalizedText;
  description: LocalizedText;
  thank_you: LocalizedText;
  purpose: SurveyPurpose;
  status: SurveyStatus;
  modes: ("internal" | "field")[];
  languages: SurveyLang[];
  default_language: SurveyLang;
  version: { id: string; number: number; definition: SurveyDefinition };
  anonymous: boolean;
  one_response_per_person: boolean;
  answered: boolean;
  link_beneficiary: boolean;
  closes_at: string | null;
}

export interface MineOut {
  device: { shared: boolean };
  surveys: CollectSurvey[];
}

export interface ResponseIn {
  client_uuid: string;
  version_id: string;
  channel: "internal" | "field";
  language: SurveyLang;
  answers: Record<string, unknown>;
  beneficiary_id?: string | null;
  household_id?: string | null;
  location_label?: string;
  started_at?: string | null;
  submitted_at?: string | null;
}

export type SyncStatus = "created" | "duplicate" | "rejected";
export interface SyncResult {
  client_uuid: string;
  status: SyncStatus;
  response_id: string | null;
  error: string | null;
  question_key: string | null;
}

export interface PublicSurveyOut {
  title: LocalizedText;
  description: LocalizedText;
  thank_you: LocalizedText;
  consent_text: LocalizedText;
  languages: SurveyLang[];
  default_language: SurveyLang;
  anonymous: boolean;
  one_response_per_person: boolean;
  charity_name: string;
  charity_logo_url: string;
  charity_privacy_url: string;
  version: { id: string; number: number; definition: SurveyDefinition };
  ticket: string;
}

/** A photo or signature picked in the form, before (or after) its upload. */
export interface SurveyMediaValue {
  kind: "media";
  client_media_id: string;
  blob: Blob;
  name: string;
  /** Set once uploaded (a retry reuses `client_media_id`, the server answers the same id). */
  media_id: string | null;
}

export interface GpsValue {
  lat: number;
  lng: number;
  accuracy: number | null;
}
