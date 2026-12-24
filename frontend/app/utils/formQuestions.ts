/**
 * The questions of an application form as the editor sees them. The form keeps its own rows (`ApplicationFormField`:
 * the "sensitive" mark, the record field an answer fills, its order); this file converts a row to a canonical question
 * and back. The row a question came from rides along (`source`), so anything the editor does not show goes back
 * unchanged. Surveys stay apart (versioned, conditional).
 */

export type CanonicalType =
  | "short_text" | "long_text" | "email" | "phone" | "number" | "date"
  | "single_choice" | "multiple_choice" | "yes_no" | "file";

/** Canonical type → the form row's own name. */
const STORE_TYPES: Record<CanonicalType, string> = {
  short_text: "text", long_text: "long_text", email: "email", phone: "phone", number: "number", date: "date",
  single_choice: "select", multiple_choice: "multi_select", yes_no: "yes_no", file: "file",
};
export const CANONICAL_TYPES = Object.keys(STORE_TYPES) as CanonicalType[];

export const CHOICE_CANONICAL = new Set<CanonicalType>(["single_choice", "multiple_choice"]);

export function toCanonicalType(stored: string): CanonicalType {
  const found = (Object.entries(STORE_TYPES) as [CanonicalType, string][]).find(([, s]) => s === stored);
  if (!found) throw new Error(`${stored} is not a question type of an application form`);
  return found[0];
}

/** One question as the editor sees it. */
export interface FormQuestion {
  uid: string;
  type: CanonicalType;
  label: string;
  help_text: string;
  options: string[];
  required: boolean;
  /** Own question marked "sensitive". */
  is_sensitive: boolean;
  /** Record field the answer fills ("" = own question). */
  maps_to: string;
  /** A record field the record cannot exist without: always asked, always required. */
  locked: boolean;
  /** Effective sensitivity shown as a badge (standard fields follow the record's privacy rules). */
  sensitive: boolean;
  /** The form row this question came from, untouched (null for a new question). */
  source: Readonly<Record<string, unknown>> | null;
}

/** A form row: `ApplicationFormField` or a builder draft of one. */
export type StoreItem = { label: string; field_type: string; options: string[]; required: boolean };

let tempId = 0;
export const newQuestionUid = () => `q-${++tempId}`;

const text = (value: unknown) => (typeof value === "string" ? value : "");

export function toQuestion(item: StoreItem): FormQuestion {
  const raw = item as StoreItem & Record<string, unknown>;
  return {
    uid: text(raw.uid) || text(raw.id) || newQuestionUid(),
    type: toCanonicalType(item.field_type),
    label: item.label,
    help_text: text(raw.help_text),
    options: [...item.options],
    required: item.required,
    is_sensitive: raw.is_sensitive === true,
    maps_to: text(raw.maps_to),
    locked: raw.locked === true,
    sensitive: raw.sensitive === true,
    source: { ...raw },
  };
}

/** A new question; documents and anything on an aid form start out "sensitive". */
export function newQuestion(type: CanonicalType, opts: { sensitive?: boolean } = {}): FormQuestion {
  const sensitive = type === "file" || opts.sensitive === true;
  return {
    uid: newQuestionUid(), type, label: "", help_text: "", options: [], required: false,
    is_sensitive: sensitive, maps_to: "", locked: false, sensitive, source: null,
  };
}

/** The form row for a question: its source with the edited values on top. */
export function toStoreItem<T extends StoreItem = StoreItem>(question: FormQuestion): T {
  const base: Record<string, unknown> = question.source
    ? { ...question.source }
    : { uid: question.uid, id: null };
  const fieldType = STORE_TYPES[question.type];
  // A non-choice question sends no options, unless it kept the very type it was stored with.
  const keepsType = question.source?.field_type === fieldType;
  return {
    ...base,
    label: question.label,
    field_type: fieldType,
    options: CHOICE_CANONICAL.has(question.type) || keepsType ? [...question.options] : [],
    required: question.required,
    help_text: question.help_text,
    maps_to: question.maps_to,
    is_sensitive: question.is_sensitive,
    locked: question.locked,
    sensitive: question.sensitive,
  } as unknown as T;
}

export function toQuestions(items: readonly StoreItem[]): FormQuestion[] {
  return items.map((item) => toQuestion(item));
}

export function toStoreItems<T extends StoreItem = StoreItem>(questions: readonly FormQuestion[]): T[] {
  return questions.map((q) => toStoreItem<T>(q));
}

export function parseQuestionOptions(value: string): string[] {
  return [...new Set(value.split(/[\n,]/).map((o) => o.trim()).filter(Boolean))];
}

export function formatQuestionOptions(options: readonly string[]): string {
  return options.join("\n");
}

/** i18n keys of what is wrong with a question ("" = fine). */
export function questionProblems(question: FormQuestion): { label: string; options: string } {
  return {
    label: question.label.trim() ? "" : "forms.editor.errors.labelRequired",
    options: CHOICE_CANONICAL.has(question.type) && question.options.length === 0 ? "forms.editor.errors.optionsRequired" : "",
  };
}

export function moveQuestion<T>(list: readonly T[], index: number, delta: -1 | 1): T[] {
  const target = index + delta;
  if (target < 0 || target >= list.length) return [...list];
  const next = [...list];
  [next[index], next[target]] = [next[target]!, next[index]!];
  return next;
}
