import type { GpsValue, SurveyDefinition, SurveyMediaValue, SurveyQuestion } from "~/types/surveys";
import { computeVisibility, isMissing, type Answers } from "~/utils/surveys/conditions";

/** i18n keys (under `surveys.renderer.errors`) of what the person must fix before sending. */
export type AnswerProblem = "required" | "tooLong" | "notNumber" | "notInteger" | "belowMin" | "aboveMax" | "tooFew" | "tooMany" | "badDate";

const TEXT_LIMITS: Partial<Record<SurveyQuestion["type"], number>> = { short_text: 500, long_text: 5000 };

export function isMediaValue(value: unknown): value is SurveyMediaValue {
  return !!value && typeof value === "object" && (value as { kind?: unknown }).kind === "media";
}

export function isGpsValue(value: unknown): value is GpsValue {
  const v = value as GpsValue | null;
  return !!v && typeof v === "object" && typeof v.lat === "number" && typeof v.lng === "number";
}

function numberProblem(question: SurveyQuestion, value: unknown): AnswerProblem | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return "notNumber";
  if (question.integer && !Number.isInteger(value)) return "notInteger";
  if (question.min !== null && value < question.min) return "belowMin";
  if (question.max !== null && value > question.max) return "aboveMax";
  return null;
}

function selectionProblem(question: SurveyQuestion, value: unknown): AnswerProblem | null {
  const count = Array.isArray(value) ? value.length : 0;
  if (question.min !== null && count < question.min) return "tooFew";
  if (question.max !== null && count > question.max) return "tooMany";
  return null;
}

function dateProblem(value: unknown): AnswerProblem | null {
  const match = typeof value === "string" ? /^(\d{4})-\d{2}-\d{2}$/.exec(value) : null;
  const year = match ? Number(match[1]) : 0;
  return year >= 1900 && year <= 2100 ? null : "badDate";
}

/** What is wrong with one answer (the server checks the same; this only saves a round trip). */
export function answerProblem(question: SurveyQuestion, value: unknown): AnswerProblem | null {
  if (isMissing(value)) return question.required ? "required" : null;
  const limit = TEXT_LIMITS[question.type];
  if (limit && typeof value === "string" && value.trim().length > limit) return "tooLong";
  if (question.type === "number") return numberProblem(question, value);
  if (question.type === "multiple_choice") return selectionProblem(question, value);
  if (question.type === "date") return dateProblem(value);
  return null;
}

/** Problems of the visible questions (in `keys`, or all): required applies only to what is shown. */
export function validateAnswers(definition: SurveyDefinition, answers: Answers, keys?: Set<string>): Record<string, AnswerProblem> {
  const visible = computeVisibility(definition, answers).questions;
  const problems: Record<string, AnswerProblem> = {};
  for (const section of definition.sections) {
    for (const question of section.questions) {
      if (!visible.has(question.key) || (keys && !keys.has(question.key))) continue;
      const problem = answerProblem(question, answers[question.key]);
      if (problem) problems[question.key] = problem;
    }
  }
  return problems;
}

/** Media answers become `{media_id}` once uploaded; until then they stay out of what is sent. */
export function serializeAnswers(answers: Answers): Answers {
  const out: Answers = {};
  for (const [key, value] of Object.entries(answers)) {
    if (isMediaValue(value)) {
      if (value.media_id) out[key] = { media_id: value.media_id };
    } else {
      out[key] = value;
    }
  }
  return out;
}

export function mediaOf(answers: Answers): [string, SurveyMediaValue][] {
  return Object.entries(answers).filter((entry): entry is [string, SurveyMediaValue] => isMediaValue(entry[1]));
}
