import type { ScoreCriterion } from "~/types/orphanWorkflow";
import type { OrphanSettings, SettingsInput } from "~/types/orphans";
import { ORPHAN_CLASSES } from "~/utils/orphans";
import { SCORE_CRITERIA } from "~/utils/orphanWorkflow";

/**
 * The orphan programme settings form (limits: the backend's `SettingsIn`).
 * Numbers are kept as typed text, so an empty optional field means "none" (the fiqh age limit).
 */
export interface SettingsDraft {
  accepted_classes: string[];
  intake_min_age: string;
  intake_max_age: string;
  exit_age: string;
  exit_at_school_year_end: boolean;
  school_year_end_month: string;
  school_year_end_day: string;
  fiqh_age_limit: string;
  fiqh_note: string;
  file_prefix: string;
  visit_interval_months: string;
  // The priority score (0 = criterion off) and the reassessment interval.
  score_weights: Record<ScoreCriterion, string>;
  waiting_points_per_month: string;
  waiting_points_max: string;
  reassessment_interval_months: string;
}

/** A form field: a draft key, or one criterion's weight (`score_weights.<criterion>`). */
export type SettingsField = Exclude<keyof SettingsDraft, "score_weights"> | `score_weights.${ScoreCriterion}`;
/** An i18n key under `orphans.settings.errors` and its parameters. */
export interface SettingsError {
  key: string;
  params?: Record<string, number>;
}
export type SettingsErrors = Partial<Record<SettingsField, SettingsError>>;

type WholeField =
  | "intake_min_age" | "intake_max_age" | "exit_age" | "fiqh_age_limit" | "visit_interval_months"
  | "waiting_points_per_month" | "waiting_points_max" | "reassessment_interval_months";
export const SETTINGS_LIMITS: Record<WholeField, readonly [number, number]> = {
  intake_min_age: [0, 25],
  intake_max_age: [0, 25],
  exit_age: [1, 30],
  fiqh_age_limit: [1, 30],
  visit_interval_months: [1, 24],
  waiting_points_per_month: [0, 20],
  waiting_points_max: [0, 100],
  reassessment_interval_months: [1, 36],
};
/** A criterion's weight (the server's `invalid_weights`). */
export const WEIGHT_LIMITS = [0, 100] as const;
export const FIQH_NOTE_MAX = 300;
/** Latin capitals only: the server upper-cases and accepts `^[A-Z]{1,6}$` (codes.FILE_PREFIX). */
const FILE_PREFIX = /^[A-Z]{1,6}$/;
// A school year cannot end on 29 February; the server moves a too-late day to the month's last day anyway.
const MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
const OPTIONAL: readonly WholeField[] = ["fiqh_age_limit"];
const REQUIRED_WHOLE = [
  "intake_min_age", "intake_max_age", "exit_age", "visit_interval_months",
  "waiting_points_per_month", "waiting_points_max", "reassessment_interval_months",
] as const;

export function daysInMonth(month: number): number {
  return MONTH_DAYS[month - 1] ?? 31;
}

const text = (value: number | null) => (value === null ? "" : String(value));

export function draftFromSettings(s: OrphanSettings): SettingsDraft {
  return {
    accepted_classes: [...s.accepted_classes],
    intake_min_age: text(s.intake_min_age),
    intake_max_age: text(s.intake_max_age),
    exit_age: text(s.exit_age),
    exit_at_school_year_end: s.exit_at_school_year_end,
    school_year_end_month: text(s.school_year_end_month),
    school_year_end_day: text(s.school_year_end_day),
    fiqh_age_limit: text(s.fiqh_age_limit),
    fiqh_note: s.fiqh_note,
    file_prefix: s.file_prefix,
    visit_interval_months: text(s.visit_interval_months),
    score_weights: Object.fromEntries(SCORE_CRITERIA.map((key) => [key, text(s.score_weights?.[key] ?? 0)])) as Record<ScoreCriterion, string>,
    waiting_points_per_month: text(s.waiting_points_per_month),
    waiting_points_max: text(s.waiting_points_max),
    reassessment_interval_months: text(s.reassessment_interval_months),
  };
}

/** A typed whole number: null when empty, NaN when it is not one. */
export function wholeNumber(value: string): number | null {
  const clean = value.trim();
  if (!clean) return null;
  return /^\d{1,3}$/.test(clean) ? Number(clean) : Number.NaN;
}

export const cleanPrefix = (value: string) => value.trim().toUpperCase();
export const validPrefix = (value: string) => FILE_PREFIX.test(cleanPrefix(value));

function rangeError(draft: SettingsDraft, field: WholeField): SettingsError | undefined {
  const n = wholeNumber(draft[field]);
  const [min, max] = SETTINGS_LIMITS[field];
  if (n === null) return OPTIONAL.includes(field) ? undefined : { key: "orphans.settings.errors.required" };
  if (Number.isNaN(n) || n < min || n > max) return { key: "orphans.settings.errors.range", params: { min, max } };
  return undefined;
}

/** What the form must fix before saving (the server checks the same and answers `error.orphans.*`). */
export function settingsErrors(draft: SettingsDraft): SettingsErrors {
  const errors: SettingsErrors = {};
  if (!draft.accepted_classes.length) errors.accepted_classes = { key: "orphans.settings.errors.classesRequired" };
  for (const field of Object.keys(SETTINGS_LIMITS) as WholeField[]) {
    const problem = rangeError(draft, field);
    if (problem) errors[field] = problem;
  }
  const min = wholeNumber(draft.intake_min_age);
  const max = wholeNumber(draft.intake_max_age);
  if (!errors.intake_min_age && !errors.intake_max_age && min !== null && max !== null && min > max) {
    errors.intake_max_age = { key: "orphans.settings.errors.ageOrder" };
  }
  const day = wholeNumber(draft.school_year_end_day);
  const lastDay = daysInMonth(Number(draft.school_year_end_month));
  if (day === null || Number.isNaN(day) || day < 1 || day > lastDay) {
    errors.school_year_end_day = { key: "orphans.settings.errors.range", params: { min: 1, max: lastDay } };
  }
  if (draft.fiqh_note.trim().length > FIQH_NOTE_MAX) errors.fiqh_note = { key: "orphans.settings.errors.tooLong", params: { max: FIQH_NOTE_MAX } };
  if (!validPrefix(draft.file_prefix)) errors.file_prefix = { key: "orphans.settings.errors.prefix" };
  const [low, high] = WEIGHT_LIMITS;
  for (const key of SCORE_CRITERIA) {
    const n = wholeNumber(draft.score_weights[key]);
    if (n === null) errors[`score_weights.${key}` as const] = { key: "orphans.settings.errors.required" };
    else if (Number.isNaN(n) || n < low || n > high) errors[`score_weights.${key}` as const] = { key: "orphans.settings.errors.range", params: { min: low, max: high } };
  }
  return errors;
}

const sameClasses = (a: readonly string[], b: readonly string[]) => a.length === b.length && a.every((value) => b.includes(value));

/** Only what changed (the PUT keeps everything it is not sent); an emptied optional limit is cleared. */
export function settingsChanges(s: OrphanSettings, draft: SettingsDraft): SettingsInput {
  const out: SettingsInput = {};
  if (!sameClasses(s.accepted_classes, draft.accepted_classes)) {
    out.accepted_classes = ORPHAN_CLASSES.filter((value) => draft.accepted_classes.includes(value));
  }
  for (const field of [...REQUIRED_WHOLE, "school_year_end_month", "school_year_end_day"] as const) {
    const n = wholeNumber(draft[field]);
    if (n !== null && !Number.isNaN(n) && n !== s[field]) out[field] = n;
  }
  if (draft.exit_at_school_year_end !== s.exit_at_school_year_end) out.exit_at_school_year_end = draft.exit_at_school_year_end;
  const note = draft.fiqh_note.trim();
  if (note !== s.fiqh_note) out.fiqh_note = note;
  const prefix = cleanPrefix(draft.file_prefix);
  if (prefix !== s.file_prefix) out.file_prefix = prefix;
  const fiqh = wholeNumber(draft.fiqh_age_limit);
  if (fiqh === null && s.fiqh_age_limit !== null) out.clear_fiqh_age_limit = true;
  else if (fiqh !== null && fiqh !== s.fiqh_age_limit) out.fiqh_age_limit = fiqh;
  // The PUT merges the weights; the whole object is sent when one changed, so what is saved is what the form shows.
  const weights = Object.fromEntries(SCORE_CRITERIA.map((key) => [key, wholeNumber(draft.score_weights[key])])) as Record<ScoreCriterion, number | null>;
  const typed = SCORE_CRITERIA.every((key) => weights[key] !== null && !Number.isNaN(weights[key]));
  if (typed && SCORE_CRITERIA.some((key) => weights[key] !== (s.score_weights?.[key] ?? 0))) {
    out.score_weights = weights as Record<ScoreCriterion, number>;
  }
  return out;
}

/** The criteria's weights as typed, summed (a hint only: the server does not need them to add up to 100). */
export function weightTotal(draft: Pick<SettingsDraft, "score_weights">): number {
  return SCORE_CRITERIA.reduce((sum, key) => {
    const n = wholeNumber(draft.score_weights[key]);
    return n === null || Number.isNaN(n) ? sum : sum + n;
  }, 0);
}

/** `CH-000042`: the prefix and six digits (codes.next_file_number). */
export function fileNumberExample(prefix: string, next: number): string {
  return `${prefix}-${String(next).padStart(6, "0")}`;
}
