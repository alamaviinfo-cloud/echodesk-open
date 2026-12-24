// Volunteer spreadsheet import: POST /charities/{id}/volunteers/import/preview | commit,
// GET …/import/template.xlsx (backend api/volunteers/import_schemas.py).
import type { ImportFieldInfo, ImportIssue, ImportPreviewBase } from "~/types/import";

export type ImportOnDuplicate = "skip" | "update_empty" | "create_anyway";
export type ImportRowAction = "create" | "update" | "restore" | "skip" | "error";
export type ImportRowResult = "created" | "updated" | "restored" | "unchanged" | "skipped" | "failed";
export type ImportDefaultStatus = "applied" | "under_review" | "approved" | "active" | "inactive";
/** Preview list filters (chips). */
export type ImportRowFilter = "all" | "create" | "update" | "skip" | "error" | "warning";

export interface VolunteerImportField extends ImportFieldInfo {
  /** Several columns may feed it (skills, languages…). */
  multiple: boolean;
}

export interface ImportLeveledItem {
  name: string;
  /** Only when the sheet gave one ("First aid (expert)"). */
  level: string | null;
}

export interface ImportDuplicate {
  source: "existing" | "file";
  /** email | phone | national_id | sensitive */
  by: string[];
  volunteer: { id: string; code: string; name: string } | null;
  row: number | null;
}

export interface ImportPreviewRow {
  row: number;
  values: Record<string, string | boolean | string[] | ImportLeveledItem[] | undefined>;
  /** Sensitive fields that had a value this viewer may not see. */
  hidden: string[];
  errors: ImportIssue[];
  warnings: ImportIssue[];
  duplicate: ImportDuplicate | null;
  restores: boolean;
  actions: Record<ImportOnDuplicate, ImportRowAction>;
}

export interface ImportSummary {
  total: number;
  valid: number;
  errors: number;
  warnings: number;
  duplicates_existing: number;
  duplicates_in_file: number;
  restores: number;
}

export interface VolunteerImportPreview extends ImportPreviewBase<VolunteerImportField> {
  rows: ImportPreviewRow[];
  summary: ImportSummary;
  can_update: boolean;
  default_statuses: ImportDefaultStatus[];
}

export interface VolunteerImportOptions {
  on_duplicate: ImportOnDuplicate;
  default_status: ImportDefaultStatus;
  dry_run?: boolean;
}

export interface ImportCommitRow {
  row: number;
  result: ImportRowResult;
  volunteer_id: string | null;
  name: string;
  errors: ImportIssue[];
}

export interface VolunteerImportResult {
  total: number;
  created: number;
  updated: number;
  restored: number;
  unchanged: number;
  skipped: number;
  failed: number;
  dry_run: boolean;
  /** Change-history request of the import (undo it as one step); null when nothing was written. */
  request_id: string | null;
  rows: ImportCommitRow[];
}
