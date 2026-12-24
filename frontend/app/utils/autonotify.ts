import { addDaysIso, parseIsoDate } from "~/utils/date";
import type { BadgeVariant, StatusFamily } from "~/utils/status";
import type {
  AutoNotifyCategory,
  AutoNotifyLocale,
  AutoNotifyLogFilters,
  AutoNotifyLogRow,
  AutoNotifyRule,
  AutoNotifySendStatus,
  AutoNotifyTextField,
  AutoNotifyTextPatch,
} from "~/types/autonotify";

/**
 * Automatic e-mails: the pure rules of the screens. The rule list comes from the server; nothing here names a rule key.
 * Text checks mirror `apps/autonotify/texts.py` so the editor says what is wrong before saving; the server checks again.
 */

export const AUTONOTIFY_LOCALES: readonly AutoNotifyLocale[] = ["tr", "en", "ar"];
export const SEND_STATUSES: readonly AutoNotifySendStatus[] = ["deferred", "queued", "sent", "skipped", "failed"];
export const TEXT_LIMITS: Record<AutoNotifyTextField, number> = { subject: 200, body: 5000 };
/** An application form's scope (its applications' e-mails follow the form's own texts). */
export const applicationFormScope = (formId: string) => `applications.form:${formId}`;

// ── Labels ──

type Translate = { t: (key: string) => string; te: (key: string) => boolean };

/** The words of a server label key, or a readable fallback when the app has no words for it. */
export function labelOf(i18n: Translate, key: string | null | undefined, fallback: string): string {
  if (key && i18n.te(key)) return i18n.t(key);
  const tail = fallback.split(/[.:]/).pop() || fallback;
  const words = tail.replace(/_/g, " ").trim();
  return words ? words.charAt(0).toLocaleUpperCase() + words.slice(1) : fallback;
}

export const CATEGORY_VARIANT: Record<AutoNotifyCategory, BadgeVariant> = {
  transactional: "info",
  reminder: "primary",
};

// ── Timing ──

export type OffsetUnit = "days" | "hours" | "minutes";
export type OffsetDirection = "before" | "after";
export interface OffsetParts {
  amount: number;
  unit: OffsetUnit;
  direction: OffsetDirection;
}

export const UNIT_MINUTES: Record<OffsetUnit, number> = { days: 1440, hours: 60, minutes: 1 };

/** Signed minutes → the largest whole unit ("3 days before"). Zero reads as "0 minutes after". */
export function splitOffset(minutes: number): OffsetParts {
  const direction: OffsetDirection = minutes < 0 ? "before" : "after";
  const size = Math.abs(minutes);
  const unit: OffsetUnit = size && size % 1440 === 0 ? "days" : size && size % 60 === 0 ? "hours" : "minutes";
  return { amount: size / UNIT_MINUTES[unit], unit, direction };
}

export function joinOffset(parts: OffsetParts): number {
  const size = Math.round(Math.abs(parts.amount) * UNIT_MINUTES[parts.unit]);
  return parts.direction === "before" ? -size : size;
}

/** The directions a rule's range allows (a reminder may only move between "14 days before" and "1 hour before"). */
export function allowedDirections(rule: Pick<AutoNotifyRule, "min_offset_minutes" | "max_offset_minutes">): OffsetDirection[] {
  const min = rule.min_offset_minutes ?? 0;
  const max = rule.max_offset_minutes ?? 0;
  return [...(min < 0 ? (["before"] as const) : []), ...(max >= 0 ? (["after"] as const) : [])];
}

export function offsetInRange(rule: Pick<AutoNotifyRule, "min_offset_minutes" | "max_offset_minutes">, minutes: number): boolean {
  return Number.isInteger(minutes) && minutes >= (rule.min_offset_minutes ?? 0) && minutes <= (rule.max_offset_minutes ?? 0);
}

// ── Text checks (mirror of apps/autonotify/texts.py `check`) ──

const PLACEHOLDER = /\{([a-z][a-z0-9_]{0,39})\}/g;
const HTML = /<\s*\/?\s*[a-zA-Z!]|&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);/;
const CONTROL = /[\x00-\x08\x0b-\x1f\x7f]/;

export function usedPlaceholders(text: string): string[] {
  return [...new Set([...(text ?? "").matchAll(PLACEHOLDER)].map((match) => match[1]!))];
}

/** The API error code the server would answer for this text, or null when it would accept it. */
export function textProblem(text: string, field: AutoNotifyTextField, allowed: readonly string[]): string | null {
  const value = (text ?? "").replace(/\r\n?/g, "\n").trim();
  if (!value) return "error.autonotify.text_required";
  if (value.length > TEXT_LIMITS[field]) return "error.autonotify.text_too_long";
  if (CONTROL.test(value) || (field !== "body" && value.includes("\n"))) return "error.autonotify.invalid_text";
  if (HTML.test(value)) return "error.autonotify.html_not_allowed";
  if (usedPlaceholders(value).some((key) => !allowed.includes(key))) return "error.autonotify.unknown_placeholder";
  if (/[{}]/.test(value.replace(PLACEHOLDER, ""))) return "error.autonotify.invalid_placeholder";
  return null;
}

/** Puts `{key}` where the caret was (replacing a selection); returns the new text and caret. */
export function insertPlaceholder(text: string, key: string, start = text.length, end = start): { text: string; caret: number } {
  const token = `{${key}}`;
  const from = Math.max(0, Math.min(start, text.length));
  const to = Math.max(from, Math.min(end, text.length));
  return { text: text.slice(0, from) + token + text.slice(to), caret: from + token.length };
}

export type TextDraft = Record<AutoNotifyLocale, Record<AutoNotifyTextField, string>>;

export function draftOf(rule: AutoNotifyRule): TextDraft {
  const one = (locale: AutoNotifyLocale) => {
    const { subject, body } = rule.templates[locale];
    return { subject, body };
  };
  return { tr: one("tr"), en: one("en"), ar: one("ar") };
}

export const TEXT_FIELDS: readonly AutoNotifyTextField[] = ["subject", "body"];

/**
 * Only what changed goes to the server. At the organization, a text put back word for word to the built-in one is
 * sent as null, so the rule follows the built-in text again (and later improvements to it).
 */
export function templatePatch(rule: AutoNotifyRule, draft: TextDraft): Partial<Record<AutoNotifyLocale, AutoNotifyTextPatch>> {
  const patch: Partial<Record<AutoNotifyLocale, AutoNotifyTextPatch>> = {};
  for (const locale of AUTONOTIFY_LOCALES) {
    for (const field of TEXT_FIELDS) {
      const value = draft[locale][field].replace(/\r\n?/g, "\n").trim();
      if (value === rule.templates[locale][field]) continue;
      const builtIn = !rule.scope && value === rule.default_templates[locale][field];
      (patch[locale] ??= {})[field] = builtIn ? null : value;
    }
  }
  return patch;
}

export function draftProblems(rule: AutoNotifyRule, draft: TextDraft): Partial<Record<`${AutoNotifyLocale}.${AutoNotifyTextField}`, string>> {
  const allowed = rule.placeholders.map((placeholder) => placeholder.key);
  const problems: Partial<Record<`${AutoNotifyLocale}.${AutoNotifyTextField}`, string>> = {};
  for (const locale of AUTONOTIFY_LOCALES) {
    for (const field of TEXT_FIELDS) {
      const problem = textProblem(draft[locale][field], field, allowed);
      if (problem) problems[`${locale}.${field}`] = problem;
    }
  }
  return problems;
}

// ── Grouping ──

export interface RuleKindGroup {
  recordKind: string;
  labelKey: string;
  rules: AutoNotifyRule[];
}
export interface RuleModuleGroup {
  module: string | null;
  kinds: RuleKindGroup[];
}

/** Rules by module (core first), then record kind, keeping the server's order inside. */
export function groupRules(rules: readonly AutoNotifyRule[]): RuleModuleGroup[] {
  const modules = new Map<string | null, Map<string, RuleKindGroup>>();
  for (const rule of rules) {
    const kinds = modules.get(rule.module) ?? new Map<string, RuleKindGroup>();
    modules.set(rule.module, kinds);
    const group = kinds.get(rule.record_kind) ?? { recordKind: rule.record_kind, labelKey: rule.record_kind_label_key, rules: [] };
    kinds.set(rule.record_kind, group);
    group.rules.push(rule);
  }
  return [...modules.entries()]
    .sort(([a], [b]) => (a === null ? -1 : b === null ? 1 : a.localeCompare(b)))
    .map(([module, kinds]) => ({ module, kinds: [...kinds.values()] }));
}

// ── Send log ──

/** What a log row's state reads as: an e-mail handed to the mailer shows the mailer's own outcome. */
export function shownStatus(row: Pick<AutoNotifyLogRow, "status" | "delivery">): AutoNotifySendStatus {
  if (row.status === "queued" && row.delivery === "sent") return "sent";
  if (row.status === "queued" && row.delivery === "failed") return "failed";
  return row.status;
}

export const STATUS_FAMILY: Record<AutoNotifySendStatus, StatusFamily> = {
  deferred: "waiting",
  queued: "active",
  sent: "done",
  skipped: "closed",
  failed: "problem",
};

/** The log's query string; the day range is the viewer's local days, the end day included. */
export function logQuery(filters: AutoNotifyLogFilters, page: number, pageSize: number): string {
  const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  for (const key of ["scope", "rule_key", "record_kind", "record_id", "channel", "status", "reason"] as const) {
    const value = filters[key];
    if (value) query.set(key, value);
  }
  if (filters.from) query.set("since", parseIsoDate(filters.from).toISOString());
  if (filters.to) query.set("until", parseIsoDate(addDaysIso(filters.to, 1)).toISOString());
  return query.toString();
}
