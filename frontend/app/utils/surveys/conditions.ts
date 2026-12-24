import type {
  Condition, ConditionOp, QuestionType, SimpleCondition, SurveyDefinition, SurveyQuestion,
} from "~/types/surveys";

/**
 * Skip logic (`show_if`), exactly as the API contract defines it — the backend re-evaluates every submit with the
 * same rules, so a difference here would drop or refuse answers the person saw:
 * - in order; a question of a hidden section is hidden; a hidden question's answer is dropped and its
 *   `required` does not apply;
 * - a referenced answer is "missing" when its question is hidden or unanswered (null, "", [], absent);
 * - `answered` / `not_answered` test that; every other operator is false on a missing answer (`not_equals` and
 *   `not_in` too);
 * - texts compare trimmed and case-insensitive the Turkish way (I → ı, İ → i), likert compares the option's
 *   1-based position, dates compare their ISO strings.
 */

export type Answers = Record<string, unknown>;

const CHOICE_OPS: ConditionOp[] = ["equals", "not_equals", "in", "not_in", "answered", "not_answered"];
const ORDER_OPS: ConditionOp[] = ["gt", "gte", "lt", "lte"];
const PRESENCE_OPS: ConditionOp[] = ["answered", "not_answered"];

/** Operators a condition may use on a question of each type (the server refuses any other). */
export const ALLOWED_OPS: Record<QuestionType, ConditionOp[]> = {
  single_choice: CHOICE_OPS,
  dropdown: CHOICE_OPS,
  likert: [...CHOICE_OPS, ...ORDER_OPS],
  multiple_choice: ["contains", "in", "not_in", ...PRESENCE_OPS],
  yes_no: ["equals", "not_equals", ...PRESENCE_OPS],
  number: ["equals", "not_equals", ...ORDER_OPS, ...PRESENCE_OPS],
  rating: ["equals", "not_equals", ...ORDER_OPS, ...PRESENCE_OPS],
  short_text: ["equals", "not_equals", "contains", ...PRESENCE_OPS],
  long_text: ["equals", "not_equals", "contains", ...PRESENCE_OPS],
  date: [...ORDER_OPS, ...PRESENCE_OPS],
  gps: PRESENCE_OPS,
  photo: PRESENCE_OPS,
  signature: PRESENCE_OPS,
};

/** Unanswered: absent, null, a blank string or an empty list. */
export function isMissing(value: unknown): boolean {
  if (value === undefined || value === null) return true;
  if (typeof value === "string") return value.trim() === "";
  if (Array.isArray(value)) return value.length === 0;
  if (typeof value === "number") return !Number.isFinite(value);
  return false;
}

const fold = (value: unknown) => String(value ?? "").trim().toLocaleLowerCase("tr");
const isText = (type: QuestionType) => type === "short_text" || type === "long_text";
const asList = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);

function equals(question: SurveyQuestion, answer: unknown, value: unknown): boolean {
  if (isText(question.type)) return fold(answer) === fold(value);
  return answer === value;
}

/** The number an order operator compares: the value itself, or a likert option's 1-based position. */
function ordinal(question: SurveyQuestion, answer: unknown): number | string | null {
  if (question.type === "likert") {
    const index = question.options.findIndex((option) => option.value === answer);
    return index < 0 ? null : index + 1;
  }
  if (question.type === "date") return typeof answer === "string" ? answer : null;
  if (question.type === "number" || question.type === "rating") {
    return typeof answer === "number" && Number.isFinite(answer) ? answer : null;
  }
  return null;
}

function compare(question: SurveyQuestion, op: ConditionOp, answer: unknown, value: unknown): boolean {
  const left = ordinal(question, answer);
  if (left === null) return false;
  let right: number | string;
  if (typeof left === "string") {
    if (typeof value !== "string") return false;
    right = value;
  } else {
    if (typeof value !== "number" || !Number.isFinite(value)) return false;
    right = value;
  }
  if (op === "gt") return left > right;
  if (op === "gte") return left >= right;
  if (op === "lt") return left < right;
  return left <= right;
}

function evaluateSimple(condition: SimpleCondition, questions: Map<string, SurveyQuestion>, answers: Answers, visible: Set<string>): boolean {
  const question = questions.get(condition.question);
  const answer = question && visible.has(question.key) ? answers[question.key] : undefined;
  const missing = !question || isMissing(answer);
  if (condition.op === "answered") return !missing;
  if (condition.op === "not_answered") return missing;
  if (missing || !question) return false;
  const value = condition.value;
  const multiple = question.type === "multiple_choice";
  switch (condition.op) {
    case "equals":
      return equals(question, answer, value);
    case "not_equals":
      return !equals(question, answer, value);
    case "in":
      return multiple ? asList(answer).some((item) => asList(value).includes(item)) : asList(value).includes(answer);
    case "not_in":
      return multiple ? !asList(answer).some((item) => asList(value).includes(item)) : !asList(value).includes(answer);
    case "contains":
      if (multiple) return asList(answer).includes(value);
      return isText(question.type) && String(answer).trim().toLocaleLowerCase("tr").includes(String(value ?? "").trim().toLocaleLowerCase("tr"));
    default:
      return compare(question, condition.op, answer, value);
  }
}

export function conditionItems(condition: Condition): SimpleCondition[] {
  if ("all" in condition) return condition.all;
  if ("any" in condition) return condition.any;
  return [condition];
}

export function evaluateCondition(condition: Condition | null, questions: Map<string, SurveyQuestion>, answers: Answers, visible: Set<string>): boolean {
  if (!condition) return true;
  if ("all" in condition) return condition.all.every((item) => evaluateSimple(item, questions, answers, visible));
  if ("any" in condition) return condition.any.some((item) => evaluateSimple(item, questions, answers, visible));
  return evaluateSimple(condition, questions, answers, visible);
}

export interface Visibility {
  sections: Set<string>;
  questions: Set<string>;
}

/** Which sections and questions show for these answers (evaluated in order: only earlier questions count). */
export function computeVisibility(definition: SurveyDefinition, answers: Answers): Visibility {
  const questions = new Map(definition.sections.flatMap((section) => section.questions.map((q) => [q.key, q] as const)));
  const visible: Visibility = { sections: new Set(), questions: new Set() };
  for (const section of definition.sections) {
    if (!evaluateCondition(section.show_if, questions, answers, visible.questions)) continue;
    visible.sections.add(section.key);
    for (const question of section.questions) {
      if (evaluateCondition(question.show_if, questions, answers, visible.questions)) visible.questions.add(question.key);
    }
  }
  return visible;
}

/** The answers that are sent: visible questions only, unanswered ones left out, texts trimmed. */
export function visibleAnswers(definition: SurveyDefinition, answers: Answers): Answers {
  const visible = computeVisibility(definition, answers);
  const out: Answers = {};
  for (const section of definition.sections) {
    for (const question of section.questions) {
      const value = answers[question.key];
      if (!visible.questions.has(question.key) || isMissing(value)) continue;
      out[question.key] = typeof value === "string" ? value.trim() : value;
    }
  }
  return out;
}

export function flatQuestions(definition: SurveyDefinition): SurveyQuestion[] {
  return definition.sections.flatMap((section) => section.questions);
}
