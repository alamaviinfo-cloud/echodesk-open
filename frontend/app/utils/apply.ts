import type { ApplyAnswer, PublicApplicationField, PublicApplicationForm } from "~/types/applications";
import { todayIso, toIsoDate } from "~/utils/date";
import { toAsciiDigits } from "~/utils/asciiDigits";

/**
 * The public application page's rules (mirrors the backend checks so people see
 * problems before sending): blank/invalid answers, documents, steps for long forms
 * and the multipart body the submit endpoint expects.
 */

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const PHONE_RE = /^[0-9+()\-\s./]{7,30}$/;
/** Forms longer than this are shown in steps with a progress bar. */
export const STEP_THRESHOLD = 8;
export const FIELDS_PER_STEP = 5;
/** Standard fields whose options are fixed values shown through translations. */
export const TRANSLATED_CHOICE_KEYS = new Set([
  "gender", "availability_frequency", "document_type", "marital_status", "income_level", "shelter_type", "vulnerability",
]);

export function emptyAnswer(field: PublicApplicationField): ApplyAnswer {
  if (field.field_type === "multi_select" || field.field_type === "file") return [];
  if (field.field_type === "yes_no") return null;
  return "";
}

export function isBlank(value: ApplyAnswer | undefined): boolean {
  if (value === null || value === undefined) return true;
  if (Array.isArray(value)) return value.length === 0;
  return typeof value === "string" ? !value.trim() : false;
}

function fileProblem(files: File[], limits: PublicApplicationForm["limits"]): string {
  const maxBytes = limits.max_file_mb * 1024 * 1024;
  if (files.some((f) => f.size > maxBytes)) return "apply.errors.fileTooLarge";
  const accepted = new Set(limits.accepted_types);
  // Phones sometimes report HEIC photos with an empty type; the server checks the bytes anyway.
  if (files.some((f) => f.type && !accepted.has(f.type))) return "apply.errors.fileType";
  return "";
}

/** The latest date of birth that is 18 today ("YYYY-MM-DD"). */
export function latestAdultBirthDate(now: Date = new Date()): string {
  const d = new Date(now.getFullYear() - 18, now.getMonth(), now.getDate());
  // 29 Feb has no 18th anniversary in a non-leap year: Date rolls it to 1 Mar, which is the adult day.
  return toIsoDate(d);
}

/** i18n key of the problem with one answer, or "". */
export function answerProblem(field: PublicApplicationField, value: ApplyAnswer | undefined, limits: PublicApplicationForm["limits"], kind?: PublicApplicationForm["kind"]): string {
  if (isBlank(value)) return field.required ? (field.field_type === "file" ? "apply.errors.fileRequired" : "apply.errors.required") : "";
  const text = typeof value === "string" ? value.trim() : "";
  switch (field.field_type) {
    case "email":
      return EMAIL_RE.test(text) ? "" : "apply.errors.email";
    case "phone":
      return PHONE_RE.test(toAsciiDigits(text)) && toAsciiDigits(text).replace(/\D/g, "").length >= 7 ? "" : "apply.errors.phone";
    case "number":
      return Number.isFinite(Number(toAsciiDigits(text).replace(",", "."))) ? "" : "apply.errors.number";
    case "date":
      if (field.maps_to !== "date_of_birth") return "";
      if (text > todayIso()) return "apply.errors.futureDate";
      // Volunteers are 18 or older: said on the step, not after the documents were uploaded.
      return kind === "volunteer" && text > latestAdultBirthDate() ? "apply.errors.underMinimumAge" : "";
    case "file":
      return fileProblem(value as File[], limits);
    default:
      return "";
  }
}

export function validateFields(
  fields: PublicApplicationField[],
  answers: Record<string, ApplyAnswer>,
  limits: PublicApplicationForm["limits"],
  kind?: PublicApplicationForm["kind"],
): Record<string, string> {
  const problems: Record<string, string> = {};
  for (const field of fields) {
    const problem = answerProblem(field, answers[field.id], limits, kind);
    if (problem) problems[field.id] = problem;
  }
  const fileCount = fields.filter((f) => f.field_type === "file").reduce((n, f) => n + ((answers[f.id] as File[] | undefined)?.length ?? 0), 0);
  const lastFile = [...fields].reverse().find((f) => f.field_type === "file");
  if (lastFile && fileCount > limits.max_files && !problems[lastFile.id]) problems[lastFile.id] = "apply.errors.tooManyFiles";
  return problems;
}

/** Long forms are split into steps; short ones are a single page. */
export function splitSteps(fields: PublicApplicationField[]): PublicApplicationField[][] {
  if (fields.length <= STEP_THRESHOLD) return [fields];
  const steps: PublicApplicationField[][] = [];
  for (let i = 0; i < fields.length; i += FIELDS_PER_STEP) steps.push(fields.slice(i, i + FIELDS_PER_STEP));
  return steps;
}

function apiValue(field: PublicApplicationField, value: ApplyAnswer): unknown {
  if (field.field_type === "number" && typeof value === "string") return value.trim() ? Number(toAsciiDigits(value).replace(",", ".")) : null;
  if (typeof value === "string") return field.field_type === "phone" ? toAsciiDigits(value).trim() : value.trim();
  return value;
}

/** multipart body: `payload` (JSON answers, consent, ticket, honeypot) + `file_<field id>` parts. */
export function buildSubmission(
  form: PublicApplicationForm,
  answers: Record<string, ApplyAnswer>,
  consent: boolean,
  website: string,
): FormData {
  const body = new FormData();
  const values: Record<string, unknown> = {};
  for (const field of form.fields) {
    const value = answers[field.id];
    if (field.field_type === "file") {
      for (const file of (value as File[] | undefined) ?? []) body.append(`file_${field.id}`, file, file.name);
    } else if (!isBlank(value)) {
      values[field.id] = apiValue(field, value as ApplyAnswer);
    }
  }
  // The language the applicant read (the server keeps it and words its e-mails in it).
  const language = form.language ?? "";
  body.append("payload", JSON.stringify({ answers: values, consent, ticket: form.ticket, website, ...(language ? { language } : {}) }));
  return body;
}

/** Fixed choices (gender, income level…) are stored as values and shown translated. */
export function choiceLabel(field: Pick<PublicApplicationField, "maps_to">, option: string, t: (key: string) => string): string {
  return TRANSLATED_CHOICE_KEYS.has(field.maps_to) ? t(`applications.choices.${field.maps_to}.${option}`) : option;
}

/**
 * What the applicant reads for each option: the form's label in its language (`option_labels`), else the
 * fixed choice's translation, else the option itself. The answer is always the option's value.
 */
export function optionChoices(field: PublicApplicationField, t: (key: string) => string): { value: string; label: string }[] {
  const labels = field.option_labels?.length === field.options.length ? field.option_labels : [];
  return field.options.map((value, i) => {
    const label = labels[i]?.trim();
    return { value, label: label && label !== value ? label : choiceLabel(field, value, t) };
  });
}

/** Tells the parent page of an iframe embed how tall the form is (`?embed=1`). */
export function postEmbedHeight(height: number): void {
  if (typeof window === "undefined" || window.parent === window) return;
  window.parent.postMessage({ type: "ngo-form:height", height: Math.ceil(height) }, "*");
}
