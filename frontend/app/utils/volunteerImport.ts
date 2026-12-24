import type { SelectOption } from "~/components/ui/Select.vue";
import type { ImportIssue } from "~/types/import";
import type {
  ImportLeveledItem, ImportOnDuplicate, ImportPreviewRow, ImportRowAction, ImportRowFilter, VolunteerImportField,
} from "~/types/volunteerImport";

type Translate = (key: string, params?: Record<string, unknown>) => string;
type Exists = (key: string) => boolean;

export const IMPORT_ACCEPT = ".xlsx,.xls,.csv";
/** Mirrors the backend limit (api/table_import/reader.py MAX_UPLOAD_BYTES). */
export const IMPORT_MAX_MB = 5;
export const ROW_FILTERS: ImportRowFilter[] = ["all", "create", "update", "skip", "error", "warning"];
const WRITING: ImportRowAction[] = ["create", "update", "restore"];
// Cell values the server cleaned into a choice; shown through their translations.
const CHOICE_PREFIX: Record<string, string> = {
  gender: "volunteerImport.gender",
  availability: "volunteers.freq",
  volunteer_type: "volunteers.type",
  status: "volunteers.status",
};

export function rowAction(row: ImportPreviewRow, mode: ImportOnDuplicate): ImportRowAction {
  return row.actions[mode];
}

export function matchesFilter(row: ImportPreviewRow, filter: ImportRowFilter, mode: ImportOnDuplicate): boolean {
  const action = rowAction(row, mode);
  if (filter === "all") return true;
  if (filter === "warning") return action !== "error" && row.warnings.length > 0;
  if (filter === "create") return action === "create" || action === "restore";
  return action === filter;
}

export function filterCounts(rows: ImportPreviewRow[], mode: ImportOnDuplicate): Record<ImportRowFilter, number> {
  const counts = Object.fromEntries(ROW_FILTERS.map((f) => [f, 0])) as Record<ImportRowFilter, number>;
  for (const row of rows) for (const f of ROW_FILTERS) if (matchesFilter(row, f, mode)) counts[f] += 1;
  return counts;
}

/** Rows the commit will write under this mode (create, update or restore). */
export function writeCount(rows: ImportPreviewRow[], mode: ImportOnDuplicate): number {
  return rows.filter((row) => WRITING.includes(rowAction(row, mode))).length;
}

/** Required fields no column feeds; mirrors the backend (a full-name column covers first + last name). */
export function missingRequired(mapping: (string | null)[]): string[] {
  const mapped = new Set(mapping.filter(Boolean));
  const missing: string[] = [];
  if (!mapped.has("first_name") && !mapped.has("full_name")) missing.push("first_name");
  if (!mapped.has("last_name") && !mapped.has("full_name")) missing.push("last_name");
  if (!mapped.has("email")) missing.push("email");
  return missing;
}

/** Choices for one column's select: single-value fields another column already uses are disabled. */
export function fieldOptions(fields: VolunteerImportField[], mapping: (string | null)[], index: number, t: Translate): SelectOption[] {
  const usedElsewhere = new Set(mapping.filter((key, i) => key && i !== index));
  return fields.map((field) => ({
    value: field.key,
    label: t(`volunteerImport.fields.${field.key}`),
    disabled: !field.multiple && usedElsewhere.has(field.key),
  }));
}

export function sameMapping(a: (string | null)[], b: (string | null)[]): boolean {
  return a.length === b.length && a.every((key, i) => (key || null) === (b[i] || null));
}

export function issueText(issue: ImportIssue, t: Translate, te: Exists): string {
  const key = `volunteerImport.issues.${issue.code}`;
  return te(key) ? t(key) : issue.code;
}

function leveled(item: ImportLeveledItem, prefix: string, t: Translate, te: Exists): string {
  const key = `${prefix}.${item.level}`;
  return item.level && te(key) ? `${item.name} (${t(key)})` : item.name;
}

/** A preview value as text: choices translated, lists joined, skill/language levels in brackets. */
export function displayValue(field: string, value: ImportPreviewRow["values"][string], t: Translate, te: Exists): string {
  if (value === undefined || value === null || value === "") return "";
  if (typeof value === "boolean") return t(value ? "common.yes" : "common.no");
  if (Array.isArray(value)) {
    const prefix = field === "skills" ? "volunteers.proficiency" : "volunteers.langProficiency";
    return value.map((item) => (typeof item === "string" ? item : leveled(item, prefix, t, te))).join(", ");
  }
  const prefix = CHOICE_PREFIX[field];
  return prefix && te(`${prefix}.${value}`) ? t(`${prefix}.${value}`) : String(value);
}

/** The change-history list narrowed to the import's request, where it can be undone in one step. */
export function historyLink(requestId: string): string {
  return `/history?request_id=${encodeURIComponent(requestId)}`;
}
