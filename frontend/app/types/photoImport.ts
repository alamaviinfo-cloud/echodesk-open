/**
 * Photo import (backend `api/photo_import`): a paper household form, a hand-kept list or a document photographed, read
 * by an AI model, then reviewed and approved by a person. Values are plain text.
 */

export type PhotoImportMode = "form" | "list" | "document";

export type PhotoImportDraftStatus = "queued" | "reading" | "ready" | "failed" | "approved" | "rejected";

export type PhotoImportDocType =
  | "death_certificate"
  | "birth_certificate"
  | "guardianship"
  | "caregiver_id"
  | "student_certificate"
  | "report_card"
  | "health_report"
  | "income_proof"
  | "bank_account";

export type PhotoImportGroupKind = "household" | "member" | "child" | "document";

export type PhotoImportFieldType = "text" | "date" | "bool" | "int" | "decimal" | "choice" | "multi";

/** `GET …/orphans/photo-import/status`: the screen's opening request. Money is decimal text ("1.23"). */
export interface PhotoImportStatus {
  enabled: boolean;
  can_toggle: boolean;
  can_view_log: boolean;
  modes: Record<PhotoImportMode, boolean>;
  ai: { ready: boolean; problem: string | null; model: string };
  limits: PhotoImportLimits;
}

export interface PhotoImportLimits {
  pages_per_upload: number;
  max_file_mb: number;
  /** All files of one upload together. */
  max_upload_mb: number;
  pages_per_day: number;
  pages_today: number;
  monthly_cap_usd: string;
  month_spend_usd: string;
  retention_days: number;
}

export interface PhotoImportRoundRef {
  id: string;
  name: string;
  code_prefix: string;
}

export interface PhotoImportOrphanRef {
  id: string;
  file_number: string;
}

/** A draft in the list (the uploader's own drafts only). */
export interface PhotoImportDraftSummary {
  id: string;
  upload_id: string;
  mode: PhotoImportMode;
  status: PhotoImportDraftStatus;
  error_code: string | null;
  page_count: number;
  group_count: number;
  unsure_left: number;
  created_at: string;
  read_at: string | null;
  /** Created + retention days while not approved; null once approved. */
  expires_at: string | null;
  round: PhotoImportRoundRef | null;
  orphan: PhotoImportOrphanRef | null;
  doc_type: PhotoImportDocType | "";
  /** Per-viewer short-lived link to the first page's small preview, or "". */
  preview_url: string;
}

export interface PhotoImportPage {
  id: string;
  number: number;
  width: number;
  height: number;
  /** Per-viewer link (JPEG) that expires: reload the draft when it no longer loads. */
  url: string;
  preview_url: string;
}

/** Normalised rectangle on the page `[x0, y0, x1, y1]`, top-left origin, 0–1. */
export type PhotoImportBox = [number, number, number, number];

export interface PhotoImportField {
  key: string;
  value: string;
  /** 1-based page number; null when the page is unknown. */
  page: number | null;
  /** null: highlight the whole page. */
  box: PhotoImportBox | null;
  unsure: boolean;
  confirmed: boolean;
  edited: boolean;
  sensitive: boolean;
  /**
   * The viewer lacks the permission now: `value` is "" and the field is not sent back (the server keeps it), unless it is
   * `unread` and left empty.
   */
  hidden: boolean;
  /** Something is written there that could not be read: the server holds no value. */
  unread?: boolean;
}

export interface PhotoImportIssue {
  field: string;
  code: string;
}

export interface PhotoImportDuplicate {
  source: "existing" | "file";
  by: string[];
  /** Only for `source: "file"`: the other group of the same list. */
  group_id?: string | null;
}

export interface PhotoImportGroupValidation {
  errors: PhotoImportIssue[];
  warnings: PhotoImportIssue[];
  duplicate?: PhotoImportDuplicate | null;
}

export interface PhotoImportGroup {
  id: string;
  kind: PhotoImportGroupKind;
  fields: PhotoImportField[];
  validation: PhotoImportGroupValidation;
}

export interface PhotoImportSchemaField {
  key: string;
  type: PhotoImportFieldType;
  /** Value keys of a choice or multi field (worded on this side); null for the others. */
  choices: string[] | null;
  sensitive: boolean;
}

export type PhotoImportSchema = Partial<Record<PhotoImportGroupKind, PhotoImportSchemaField[]>>;

/** The rule for a list: files open as candidates unless the approver holds `orphans.decide`. */
export interface PhotoImportStatusRule {
  enters_as: string;
  keeps_status: boolean;
}

export type PhotoImportResultKind = "orphan_import" | "assessment_import" | "document";

/** What an approval wrote (kept without content: `rows` only come with the approval answer itself). */
export interface PhotoImportResult {
  kind: PhotoImportResultKind;
  import_id: string | null;
  created: number;
  skipped: number;
  failed: number;
  orphan_id?: string | null;
  doc_type?: PhotoImportDocType | "" | null;
  approved_at?: string | null;
  rows?: PhotoImportResultRow[];
}

/** A row of the importer's own result (list: rows; form: households with `head_name` and `code`). */
export interface PhotoImportResultRow {
  row?: number;
  result?: string;
  name?: string;
  file_number?: string;
  head_name?: string;
  code?: string;
  errors?: PhotoImportIssue[];
  warnings?: PhotoImportIssue[];
  [extra: string]: unknown;
}

/** `GET …/drafts/{id}`: the review screen. */
export interface PhotoImportDraft extends PhotoImportDraftSummary {
  pages: PhotoImportPage[];
  matches_type: boolean;
  groups: PhotoImportGroup[];
  validation: { errors: PhotoImportIssue[]; warnings: PhotoImportIssue[] };
  status_rule: PhotoImportStatusRule | null;
  schema: PhotoImportSchema;
  result: PhotoImportResult | null;
}

export interface PhotoImportUploadResponse {
  upload_id: string;
  drafts: PhotoImportDraftSummary[];
}

export interface PhotoImportUploadInput {
  mode: PhotoImportMode;
  files: File[];
  /** Draft split: lists of file indexes, each index exactly once; omitted = one draft. */
  groups?: number[][];
  round_id?: string;
  orphan_id?: string;
  doc_type?: PhotoImportDocType;
}

export interface PhotoImportPatchField {
  key: string;
  value: string;
  confirmed: boolean;
}

export interface PhotoImportPatchGroup {
  /** null: a new group (the server gives it an id). */
  id: string | null;
  kind: PhotoImportGroupKind;
  fields: PhotoImportPatchField[];
}

export interface PhotoImportApproveResponse {
  draft: PhotoImportDraft;
  result: PhotoImportResult;
}

export type PhotoImportLogAction = "send" | "opened" | "approved" | "rejected" | "deleted" | "purged" | "switch_on" | "switch_off";

/** The access log (orphans.settings holders): who did what, never content. */
export interface PhotoImportLogRow {
  id: number;
  at: string;
  user: { id: string; name: string } | null;
  action: PhotoImportLogAction;
  draft_id: string | null;
  mode: PhotoImportMode | "";
  page_count: number;
  page_sha256: string[];
  model: string;
  cost_usd: string;
  outcome: "ok" | "failed" | "";
  code: string;
}
