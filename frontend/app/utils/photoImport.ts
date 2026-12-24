import { FileScan } from "lucide-vue-next";
import type {
  PhotoImportBox,
  PhotoImportDocType,
  PhotoImportDraftStatus,
  PhotoImportField,
  PhotoImportGroup,
  PhotoImportGroupKind,
  PhotoImportIssue,
  PhotoImportLogAction,
  PhotoImportMode,
  PhotoImportPatchGroup,
} from "~/types/photoImport";
import type { StatusFamily } from "~/utils/status";
import { ALL_FIELDS, type ChoiceSet } from "~/utils/assessments/choices";
import { importCodeKey, importFieldLabelKey, IMPORT_ROW_CODES } from "~/utils/assessments/importFields";

/**
 * Rules of Photo import on this side: the value sets of the API, the "not sure" gate before
 * approval, the words of fields, choices and issues (borrowed from the orphan and assessment imports), the page
 * highlight and the draft split of an upload. Nothing here decides what is saved: the server's importers do.
 */
export const PHOTO_IMPORT_ICON = FileScan;
export const PHOTO_IMPORT_PATH = "/orphans/photo-import";

export const MODES: readonly PhotoImportMode[] = ["form", "list", "document"];
export const DRAFT_STATUSES: readonly PhotoImportDraftStatus[] = ["queued", "reading", "ready", "failed", "approved", "rejected"];
export const DOC_TYPES: readonly PhotoImportDocType[] = [
  "death_certificate", "birth_certificate", "guardianship", "caregiver_id", "student_certificate", "report_card", "health_report",
  "income_proof", "bank_account",
];
/** Fields a document draft can carry (the server's `schema` says which ones this draft has). */
export const DOCUMENT_FIELDS = ["issued_on", "valid_until", "parent", "date_of_death", "date_of_birth", "id_number", "school_type", "grade"] as const;
/** What is read from each document type: only what that file needs, e.g. no parent's ID number. */
export const DOC_TYPE_FIELDS: Readonly<Record<PhotoImportDocType, readonly (typeof DOCUMENT_FIELDS)[number][]>> = {
  death_certificate: ["issued_on", "parent", "date_of_death"],
  birth_certificate: ["issued_on", "valid_until", "date_of_birth", "id_number"],
  student_certificate: ["issued_on", "valid_until", "school_type", "grade"],
  report_card: ["issued_on", "school_type", "grade"],
  guardianship: ["issued_on", "valid_until"],
  caregiver_id: ["issued_on", "valid_until"],
  health_report: ["issued_on", "valid_until"],
  income_proof: ["issued_on", "valid_until"],
  bank_account: ["issued_on"],
};
/** Codes of this package next to the importers' own (field and draft level). */
export const OWN_ISSUE_CODES = [
  "unsure_unconfirmed", "permission_lost", "value_too_long", "unknown_value", "too_many_rows", "doc_type_mismatch",
  // An unreadable phone (list), a document's end before its date; draft level: nothing to import, round gone
  "invalid_phone", "invalid_dates", "nothing_to_import", "round_missing",
  // A written household code that already exists (list); a document replacing the file's own
  "existing_household", "replaces_document",
] as const;
/** Row codes of the orphan table import (`orphans.import.issues.*`). */
export const LIST_ISSUE_CODES = [
  "age_out_of_intake_range", "already_has_file", "child_ambiguous", "child_required", "existing_child", "future_date", "household_mismatch",
  "household_missing", "household_required", "invalid_bool", "invalid_choice", "invalid_date", "invalid_reference", "other",
  "possible_duplicate", "required", "save_failed", "status_needs_decision", "status_needs_reason", "too_long",
] as const;

/** Accepted by the upload (the server sniffs the real type): photos, HEIC from phones, scanned PDFs. */
export const PHOTO_ACCEPT = "image/jpeg,image/png,image/webp,image/gif,image/heic,image/heif,.heic,.heif,application/pdf";
/** A list draft (one page) holds at most this many rows (server `max_rows`). */
export const MAX_LIST_ROWS = 40;
/** A value is at most this long. */
export const MAX_VALUE_LENGTH = 500;
/** While a draft is queued or being read, the screens ask again this often. */
export const POLL_MS = 4000;

export const DRAFT_STATUS_FAMILY: Readonly<Record<PhotoImportDraftStatus, StatusFamily>> = {
  queued: "draft",
  reading: "active",
  ready: "waiting",
  failed: "problem",
  approved: "done",
  rejected: "closed",
};

export const isWorking = (status: PhotoImportDraftStatus) => status === "queued" || status === "reading";

// ── the "not sure" gate ──

/**
 * A field the model was unsure of that nobody has confirmed, corrected or cleared yet, also an empty one that could not
 * be read: approval stays closed while one is left. A field the viewer may no longer see cannot be confirmed here, so it keeps the gate closed too.
 */
export function fieldPending(field: PhotoImportField): boolean {
  return field.unsure && !field.confirmed && !field.edited;
}

/**
 * Something is written on the paper here that could not be read: a person fills it in or leaves it empty. Whoever may
 * not see the field can only leave it empty.
 */
export const fieldUnread = (field: PhotoImportField) => fieldPending(field) && (field.hidden ? !!field.unread : !field.value.trim());

export const pendingFields = (groups: readonly PhotoImportGroup[]) => groups.flatMap((group) => group.fields.filter(fieldPending));
export const hiddenPending = (groups: readonly PhotoImportGroup[]) => pendingFields(groups).filter((field) => field.hidden && !field.unread).length;

export const errorCount = (groups: readonly PhotoImportGroup[], draftErrors: readonly PhotoImportIssue[] = []) =>
  draftErrors.length + groups.reduce((sum, group) => sum + group.validation.errors.length, 0);

/** Why "Onayla" is closed, the first reason that holds (`null`: it may be pressed). */
export type ApproveBlock = "busy" | "unsure" | "hidden" | "errors" | "empty";

export function approveBlock(state: { groups: readonly PhotoImportGroup[]; draftErrors: readonly PhotoImportIssue[]; dirty: boolean; busy: boolean }): ApproveBlock | null {
  if (state.busy) return "busy";
  if (!state.groups.length) return "empty";
  if (hiddenPending(state.groups)) return "hidden";
  if (pendingFields(state.groups).length) return "unsure";
  // Unsaved edits re-run the importers' checks first (save, then approve): the old errors may be fixed by them.
  if (!state.dirty && errorCount(state.groups, state.draftErrors)) return "errors";
  return null;
}

/**
 * The PATCH body: every group. Fields the viewer cannot see are left out (the server keeps those as they are), except one
 * that could not be read and was left empty here.
 */
export function toPatchGroups(groups: readonly PhotoImportGroup[], fresh: ReadonlySet<string> = new Set()): PhotoImportPatchGroup[] {
  return groups.map((group) => ({
    id: fresh.has(group.id) ? null : group.id,
    kind: group.kind,
    fields: group.fields.filter((field) => !field.hidden || (field.unread && field.confirmed)).map((field) => ({ key: field.key, value: field.value, confirmed: field.confirmed })),
  }));
}

/** A value typed or picked here: the server marks it edited and confirmed; we show it so until it answers. */
export function withValue(field: PhotoImportField, value: string): PhotoImportField {
  return { ...field, value, edited: field.edited || value !== field.value, confirmed: true };
}

// ── issues ──

export const fieldIssues = (issues: readonly PhotoImportIssue[], key: string) => issues.filter((issue) => issue.field === key);

/** Issues of a group that name no field of it (a row problem, a field the draft does not show). */
export function groupLevelIssues(group: PhotoImportGroup, kind: "errors" | "warnings"): PhotoImportIssue[] {
  const keys = new Set(group.fields.map((field) => field.key));
  return group.validation[kind].filter((issue) => !keys.has(issue.field));
}

/** The message key of an issue code: this package's words first, then the importer's of the mode. */
export function issueKey(mode: PhotoImportMode, code: string): string {
  if ((OWN_ISSUE_CODES as readonly string[]).includes(code)) return `photoImport.issues.${code}`;
  if (mode === "form") return (IMPORT_ROW_CODES as readonly string[]).includes(code) ? importCodeKey(code) : "photoImport.issues.unknown";
  if ((LIST_ISSUE_CODES as readonly string[]).includes(code)) return `orphans.import.issues.${code}`;
  return "photoImport.issues.unknown";
}

// ── words of fields and choices ──

/** The label key of a field (`null`: show the key itself). */
export function fieldLabelKey(kind: PhotoImportGroupKind, key: string): string | null {
  if (kind === "child") return `orphans.import.fields.${key}`;
  if (kind === "document") return (DOCUMENT_FIELDS as readonly string[]).includes(key) ? `photoImport.fields.${key}` : null;
  return importFieldLabelKey(key);
}

const LIST_CHOICES: Readonly<Record<string, string>> = {
  gender: "orphans.genders",
  father_status: "orphans.parentStatus",
  mother_status: "orphans.parentStatus",
  father_cause: "orphans.causes",
  mother_cause: "orphans.causes",
  lives_with: "orphans.livesWith",
  legal_representative: "orphans.legalRep",
  school_type: "orphans.schoolTypes",
  status: "orphans.statuses",
};
const DOCUMENT_CHOICES: Readonly<Record<string, string>> = { parent: "photoImport.parents", school_type: "orphans.schoolTypes" };
/** The roster columns of the form import and the choice lists they use. */
const MEMBER_CHOICES: Readonly<Record<string, ChoiceSet>> = {
  member_gender: "gender",
  member_relation: "member_relation",
  member_school_work: "school_work",
  member_needs: "empowerment",
};

/** The message key of a choice value (`null`: show the value itself). */
export function choiceLabelKey(kind: PhotoImportGroupKind, key: string, value: string): string | null {
  if (!value) return null;
  if (kind === "child") return LIST_CHOICES[key] ? `${LIST_CHOICES[key]}.${value}` : null;
  if (kind === "document") return DOCUMENT_CHOICES[key] ? `${DOCUMENT_CHOICES[key]}.${value}` : null;
  const set = MEMBER_CHOICES[key] ?? ALL_FIELDS.find((def) => def.key === key)?.choices;
  return set ? `assessments.choices.${set}.${value}` : null;
}

// ── value shapes (the importers read text: lists comma separated, yes/no as words) ──

export const splitMulti = (value: string): string[] => value.split(/[,;\n|]+/).map((part) => part.trim()).filter(Boolean);
export const joinMulti = (values: readonly string[]) => values.join(", ");

const TRUE_WORDS = new Set(["evet", "e", "yes", "y", "true", "1", "x", "var"]);
const FALSE_WORDS = new Set(["hayır", "hayir", "h", "no", "n", "false", "0", "yok"]);

/** A yes/no value as "yes" / "no", or "" when the text is neither (shown as it was read). */
export function boolChoice(value: string): "yes" | "no" | "" {
  const word = value.trim().toLowerCase();
  if (TRUE_WORDS.has(word)) return "yes";
  if (FALSE_WORDS.has(word)) return "no";
  return "";
}

// ── the page highlight ──

const unit = (n: unknown) => (typeof n === "number" && Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : null);

/**
 * The CSS box (percent of the page) of a field's region. The box comes from the model, so it is checked here too:
 * four finite numbers, clamped to the page, a non-empty area; anything else highlights the whole page (`null`).
 */
export function boxStyle(box: PhotoImportBox | null | undefined): { left: string; top: string; width: string; height: string } | null {
  if (!Array.isArray(box) || box.length !== 4) return null;
  const [x0, y0, x1, y1] = box.map(unit);
  if (x0 == null || y0 == null || x1 == null || y1 == null || x1 <= x0 || y1 <= y0) return null;
  const pct = (n: number) => `${(n * 100).toFixed(2)}%`;
  return { left: pct(x0), top: pct(y0), width: pct(x1 - x0), height: pct(y1 - y0) };
}

// ── splitting an upload into drafts ──

/**
 * Each picked file carries the draft number it belongs to (1, 2, …); the API wants lists of file indexes, each once,
 * in the order the drafts first appear. One draft for all = no `groups` at all.
 */
export function uploadGroups(draftOf: readonly number[]): number[][] | undefined {
  const order: number[] = [];
  const byDraft = new Map<number, number[]>();
  draftOf.forEach((draft, index) => {
    if (!byDraft.has(draft)) {
      byDraft.set(draft, []);
      order.push(draft);
    }
    byDraft.get(draft)!.push(index);
  });
  return order.length > 1 ? order.map((draft) => byDraft.get(draft)!) : undefined;
}

/** The name a picked file travels under: its place in the upload and its extension, never the name it had. */
export function pageName(file: File, index: number): string {
  const extension = /\.([a-z0-9]{2,5})$/i.exec(file.name)?.[1]?.toLowerCase() ?? (file.type === "application/pdf" ? "pdf" : "jpg");
  return `page-${index + 1}.${extension}`;
}

export const isPdf = (file: File) => file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");

/** All files of an upload together, in MB (the server's `max_upload_mb`). */
export const uploadMb = (files: readonly File[]) => files.reduce((sum, file) => sum + file.size, 0) / (1024 * 1024);

/** Files too big for the server's limit, by index (checked here only to save a refused upload). */
export const oversized = (files: readonly File[], maxMb: number) =>
  files.flatMap((file, index) => (file.size > maxMb * 1024 * 1024 ? [index] : []));
