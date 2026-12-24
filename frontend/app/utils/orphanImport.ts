import type { SelectOption } from "~/components/ui/Select.vue";
import type { ImportIssue } from "~/types/import";
import type { ImportPreview, ImportPreviewRow, ImportResultRow } from "~/types/orphans";
import { CHOICE_LABELS } from "~/utils/orphans";

/**
 * Child file table import (backend api/orphans/importing.py + import_fields.py): the screen's pure helpers. Field keys,
 * issue codes and duplicate reasons are the API contract; their words live under `orphans.import.*`.
 */

type Translate = (key: string, params?: Record<string, unknown>) => string;
type Exists = (key: string) => boolean;

export const ORPHAN_IMPORT_ACCEPT = ".xlsx,.xls,.csv";
/** api/table_import/reader.py MAX_UPLOAD_BYTES. */
export const ORPHAN_IMPORT_MAX_MB = 5;
export const ROW_FILTERS = ["all", "problems", "errors", "duplicates", "warnings", "valid"] as const;
export type RowFilter = (typeof ROW_FILTERS)[number];
export type DuplicateMode = "skip" | "create";
export type Mapping = (string | null)[];

/** The mapping the server used for this preview (its guess, or what was sent). */
export function mappingOf(preview: ImportPreview): Mapping {
  return preview.columns.map((column) => column.field);
}

export function sameMapping(a: Mapping, b: Mapping): boolean {
  return a.length === b.length && a.every((key, i) => (key || null) === (b[i] || null));
}

/**
 * One column's choices: every field once (another column's field is disabled; no orphan field takes several
 * columns), identity fields only for identity holders — the server refuses them otherwise. Without the permission a
 * column the server matched to an identity field still shows that field, locked, so "Aktarma" is a visible choice.
 */
export function fieldOptions(preview: ImportPreview, mapping: Mapping, index: number, t: Translate): SelectOption[] {
  const usedElsewhere = new Set(mapping.filter((key, i) => key && i !== index));
  return preview.fields
    .filter((field) => !field.sensitive || preview.identity_allowed || mapping[index] === field.key)
    .map((field) => {
      // The organization's own fields carry their label.
      const label = field.label || t(`orphans.import.fields.${field.key}`);
      const locked = field.sensitive && !preview.identity_allowed;
      return {
        value: field.key,
        label: locked ? t("orphans.import.mapping.identityLocked", { field: label }) : label,
        disabled: locked || usedElsewhere.has(field.key),
      };
    });
}

/**
 * What the server really needs mapped (backend importing._missing_required): a name (first name, or full name) and a household
 * reference (household code, head of household or caregiver); each key is also its `orphans.import.missing.*` word. The field
 * list's `required` flag is not that check (it marks what the list calls required, not what the import needs), so
 * the screen never reads it.
 */
export const IMPORT_NEEDS: Record<string, readonly string[]> = {
  first_name: ["first_name", "full_name"],
  household_ref: ["household_ref", "household_head", "caregiver_name"],
};

export function matchesFilter(row: ImportPreviewRow, filter: RowFilter): boolean {
  const failed = row.errors.length > 0;
  if (filter === "errors") return failed;
  if (filter === "duplicates") return !failed && !!row.duplicate;
  if (filter === "warnings") return !failed && row.warnings.length > 0;
  if (filter === "valid") return !failed && !row.duplicate;
  if (filter === "problems") return failed || !!row.duplicate || row.warnings.length > 0;
  return true;
}

export function filterCounts(rows: ImportPreviewRow[]): Record<RowFilter, number> {
  const counts = Object.fromEntries(ROW_FILTERS.map((filter) => [filter, 0])) as Record<RowFilter, number>;
  for (const row of rows) for (const filter of ROW_FILTERS) if (matchesFilter(row, filter)) counts[filter] += 1;
  return counts;
}

export function rowName(values: ImportPreviewRow["values"]): string {
  return [values.first_name, values.last_name].filter((part) => typeof part === "string" && part).join(" ");
}

/** A field's name; an issue without a field (a refused save) has none. */
export function fieldLabel(field: string, t: Translate, te: Exists): string {
  const key = `orphans.import.fields.${field}`;
  // `custom.<key>` / `household_custom.<key>` — the field's own key (its label is on the mapping screen).
  if (field.startsWith("custom.") || field.startsWith("household_custom.")) return field.slice(field.indexOf(".") + 1);
  return field && te(key) ? t(key) : "";
}

/** Issues whose words already say which field they are about. */
const WHOLE_SENTENCES: readonly string[] = ["existing_child", "household_missing", "status_needs_reason", "status_needs_decision"];

/**
 * A row issue in words: the import's own words, else the module's error text for that code (`identity_forbidden`: an
 * identity value from someone without `orphans.identity`), else "Kaydedilemedi".
 */
export function issueText(issue: ImportIssue, t: Translate, te: Exists): string {
  const key = [`orphans.import.issues.${issue.code}`, `errors.error.orphans.${issue.code}`].find((candidate) => te(candidate));
  const what = t(key ?? "orphans.import.issues.other");
  const field = WHOLE_SENTENCES.includes(issue.code) ? "" : fieldLabel(issue.field, t, te);
  return field ? `${field}: ${what}` : what;
}

/** "Already in the system (ID number)" or "Same as row 4 in the file". */
export function duplicateText(duplicate: NonNullable<ImportPreviewRow["duplicate"]>, t: Translate): string {
  const reasons = duplicate.by.map((by) => t(`orphans.import.duplicateBy.${by}`)).join(", ");
  return duplicate.source === "file"
    ? t("orphans.import.duplicate.inFile", { row: duplicate.row ?? 0, by: reasons })
    : t("orphans.import.duplicate.existing", { by: reasons });
}

/** Cells the server answers as ISO dates. */
export const DATE_FIELDS: readonly string[] = ["date_of_birth", "father_date", "mother_date", "intake_date"];

/** A cleaned cell as words: coded values translated, dates and yes/no shown, the rest as the server tidied it. */
export function valueText(field: string, value: string | boolean, t: Translate, te: Exists, date: (iso: string) => string): string {
  if (typeof value === "boolean") return t(value ? "common.yes" : "common.no");
  if (DATE_FIELDS.includes(field)) return date(value);
  const choice = CHOICE_LABELS[field];
  if (choice?.values.includes(value) && te(`${choice.prefix}.${value}`)) return t(`${choice.prefix}.${value}`);
  return value;
}

/** The row's values in the order of the field list, the name left out (it is the row's title). */
export function rowFacts(row: ImportPreviewRow, fieldOrder: readonly string[]): [string, string | boolean][] {
  const order = new Map(fieldOrder.map((key, i) => [key, i]));
  return Object.entries(row.values)
    .filter(([key, value]) => key !== "first_name" && key !== "last_name" && value !== "")
    .sort(([a], [b]) => (order.get(a) ?? 99) - (order.get(b) ?? 99));
}

/** Rows of a run that need a look first: failed, then skipped, then created. */
export function resultRowsInOrder(rows: ImportResultRow[]): ImportResultRow[] {
  const rank = { failed: 0, skipped: 1, updated: 2, created: 3, unchanged: 4 } as const;
  return [...rows].sort((a, b) => rank[a.result] - rank[b.result] || a.row - b.row);
}
