import { describe, expect, it } from "vitest";
import type { Condition, QuestionType, SurveyDefinition, SurveyQuestion } from "~/types/surveys";
import { ALLOWED_OPS, computeVisibility, evaluateCondition, isMissing, visibleAnswers } from "~/utils/surveys/conditions";
import { validateAnswers } from "~/utils/surveys/answers";
import { normalizeQuestion } from "~/utils/surveys/builder";

const q = (key: string, type: QuestionType, extra: Partial<SurveyQuestion> = {}) => normalizeQuestion({ key, type, text: { tr: key }, ...extra });
const opts = (...values: string[]) => values.map((value) => ({ value, label: { tr: value } }));

const QUESTIONS = [
  q("choice", "single_choice", { options: opts("a", "b", "c") }),
  q("multi", "multiple_choice", { options: opts("food", "rent", "fuel") }),
  q("likert", "likert", { options: opts("bad", "ok", "good", "great") }),
  q("yes", "yes_no"),
  q("num", "number"),
  q("rate", "rating"),
  q("text", "short_text"),
  q("long", "long_text"),
  q("day", "date"),
  q("gps", "gps"),
];
const byKey = new Map(QUESTIONS.map((question) => [question.key, question]));
const all = new Set(QUESTIONS.map((question) => question.key));
const check = (condition: Condition, answers: Record<string, unknown>, visible = all) => evaluateCondition(condition, byKey, answers, visible);

describe("survey conditions (contract semantics)", () => {
  it("treats absent, null, blank and empty answers as missing", () => {
    for (const value of [undefined, null, "", "   ", [], Number.NaN]) expect(isMissing(value)).toBe(true);
    for (const value of [0, false, "x", ["a"], { lat: 1, lng: 2, accuracy: null }]) expect(isMissing(value)).toBe(false);
  });

  it("answered / not_answered test presence; every other operator is false on a missing answer", () => {
    expect(check({ question: "choice", op: "answered" }, {})).toBe(false);
    expect(check({ question: "choice", op: "not_answered" }, {})).toBe(true);
    expect(check({ question: "choice", op: "answered" }, { choice: "a" })).toBe(true);
    for (const op of ["equals", "not_equals", "in", "not_in"] as const) {
      expect(check({ question: "choice", op, value: op.endsWith("in") ? ["x"] : "x" }, {})).toBe(false);
    }
    expect(check({ question: "multi", op: "not_in", value: ["food"] }, { multi: [] })).toBe(false);
    expect(check({ question: "num", op: "lt", value: 5 }, { num: null })).toBe(false);
  });

  it("counts a hidden question's answer as missing", () => {
    const hidden = new Set([...all].filter((key) => key !== "choice"));
    expect(check({ question: "choice", op: "equals", value: "a" }, { choice: "a" }, hidden)).toBe(false);
    expect(check({ question: "choice", op: "not_answered" }, { choice: "a" }, hidden)).toBe(true);
    expect(check({ question: "unknown", op: "not_answered" }, {})).toBe(true);
  });

  it("compares option values, booleans and numbers strictly", () => {
    expect(check({ question: "choice", op: "equals", value: "a" }, { choice: "a" })).toBe(true);
    expect(check({ question: "choice", op: "not_equals", value: "a" }, { choice: "b" })).toBe(true);
    expect(check({ question: "yes", op: "equals", value: true }, { yes: true })).toBe(true);
    expect(check({ question: "yes", op: "equals", value: true }, { yes: false })).toBe(false);
    expect(check({ question: "yes", op: "equals", value: false }, { yes: false })).toBe(true);
    expect(check({ question: "num", op: "equals", value: 3 }, { num: 3 })).toBe(true);
    expect(check({ question: "num", op: "equals", value: "3" }, { num: 3 })).toBe(false);
  });

  it("compares texts trimmed and case-insensitive the Turkish way", () => {
    expect(check({ question: "text", op: "equals", value: "istanbul" }, { text: "  İSTANBUL " })).toBe(true);
    expect(check({ question: "text", op: "equals", value: "ılık" }, { text: "ILIK" })).toBe(true);
    expect(check({ question: "text", op: "not_equals", value: "ankara" }, { text: "Ankara" })).toBe(false);
    expect(check({ question: "long", op: "contains", value: "KİRA" }, { long: "Ev kirası yüksek" })).toBe(true);
    expect(check({ question: "long", op: "contains", value: "gıda" }, { long: "Ev kirası" })).toBe(false);
  });

  it("in / not_in: a single answer in the list; multiple choice any selected / none selected", () => {
    expect(check({ question: "choice", op: "in", value: ["a", "b"] }, { choice: "b" })).toBe(true);
    expect(check({ question: "choice", op: "not_in", value: ["a", "b"] }, { choice: "c" })).toBe(true);
    expect(check({ question: "multi", op: "in", value: ["rent", "x"] }, { multi: ["food", "rent"] })).toBe(true);
    expect(check({ question: "multi", op: "in", value: ["fuel"] }, { multi: ["food", "rent"] })).toBe(false);
    expect(check({ question: "multi", op: "not_in", value: ["fuel"] }, { multi: ["food"] })).toBe(true);
    expect(check({ question: "multi", op: "not_in", value: ["food"] }, { multi: ["food"] })).toBe(false);
  });

  it("contains on multiple choice: the selection includes the value", () => {
    expect(check({ question: "multi", op: "contains", value: "food" }, { multi: ["food"] })).toBe(true);
    expect(check({ question: "multi", op: "contains", value: "fuel" }, { multi: ["food"] })).toBe(false);
  });

  it("orders numbers and ratings, likert by option position (1-based), dates by ISO string", () => {
    expect(check({ question: "num", op: "gt", value: 2 }, { num: 3 })).toBe(true);
    expect(check({ question: "num", op: "gte", value: 3 }, { num: 3 })).toBe(true);
    expect(check({ question: "rate", op: "lt", value: 3 }, { rate: 2 })).toBe(true);
    expect(check({ question: "rate", op: "lte", value: 1 }, { rate: 2 })).toBe(false);
    expect(check({ question: "likert", op: "gte", value: 3 }, { likert: "good" })).toBe(true);
    expect(check({ question: "likert", op: "lt", value: 2 }, { likert: "bad" })).toBe(true);
    expect(check({ question: "likert", op: "gt", value: 3 }, { likert: "good" })).toBe(false);
    expect(check({ question: "day", op: "gt", value: "2026-01-01" }, { day: "2026-03-01" })).toBe(true);
    expect(check({ question: "day", op: "lte", value: "2026-01-01" }, { day: "2026-03-01" })).toBe(false);
  });

  it("combines with all / any", () => {
    const both: Condition = { all: [{ question: "yes", op: "equals", value: true }, { question: "num", op: "gt", value: 4 }] };
    const either: Condition = { any: [{ question: "yes", op: "equals", value: true }, { question: "num", op: "gt", value: 4 }] };
    expect(check(both, { yes: true, num: 5 })).toBe(true);
    expect(check(both, { yes: true, num: 2 })).toBe(false);
    expect(check(either, { yes: false, num: 5 })).toBe(true);
    expect(check(either, { yes: false })).toBe(false);
  });

  it("allows only the contract's operators per type", () => {
    expect(ALLOWED_OPS.likert).toEqual(["equals", "not_equals", "in", "not_in", "answered", "not_answered", "gt", "gte", "lt", "lte"]);
    expect(ALLOWED_OPS.multiple_choice).toEqual(["contains", "in", "not_in", "answered", "not_answered"]);
    expect(ALLOWED_OPS.date).toEqual(["gt", "gte", "lt", "lte", "answered", "not_answered"]);
    expect(ALLOWED_OPS.photo).toEqual(["answered", "not_answered"]);
    expect(ALLOWED_OPS.short_text).toEqual(["equals", "not_equals", "contains", "answered", "not_answered"]);
  });
});

const DEFINITION: SurveyDefinition = {
  sections: [
    { key: "s_main", title: {}, description: {}, show_if: null, questions: [
      q("has_kids", "yes_no", { required: true }),
      q("kids", "number", { required: true, show_if: { question: "has_kids", op: "equals", value: true } }),
    ] },
    { key: "s_school", title: {}, description: {}, show_if: { question: "kids", op: "gt", value: 0 }, questions: [
      q("school", "single_choice", { required: true, options: opts("yes", "no") }),
      q("why", "long_text", { show_if: { question: "school", op: "equals", value: "no" } }),
    ] },
    { key: "s_end", title: {}, description: {}, show_if: null, questions: [
      q("note", "short_text", { show_if: { question: "why", op: "answered" } }),
    ] },
  ],
};

describe("visibility in order", () => {
  it("hides a section's questions and everything that depends on them", () => {
    const answers = { has_kids: false, kids: 3, school: "no", why: "Uzak", note: "x" };
    const visible = computeVisibility(DEFINITION, answers);
    expect([...visible.sections]).toEqual(["s_main", "s_end"]);
    // kids is hidden (has_kids false) → the school section's condition sees a missing answer → hidden → why hidden → note hidden.
    expect([...visible.questions]).toEqual(["has_kids"]);
  });

  it("shows the chain when the answers lead there", () => {
    const visible = computeVisibility(DEFINITION, { has_kids: true, kids: 2, school: "no", why: "Uzak" });
    expect([...visible.questions]).toEqual(["has_kids", "kids", "school", "why", "note"]);
  });

  it("drops hidden and unanswered answers before sending, trims texts", () => {
    expect(visibleAnswers(DEFINITION, { has_kids: false, kids: 3, school: "no", why: "Uzak", note: "x" })).toEqual({ has_kids: false });
    expect(visibleAnswers(DEFINITION, { has_kids: true, kids: 2, school: "yes", why: "  ", note: "" })).toEqual({ has_kids: true, kids: 2, school: "yes" });
    expect(visibleAnswers(DEFINITION, { has_kids: true, kids: 1, school: "no", why: "  Uzak  ", extra: 1 })).toEqual({ has_kids: true, kids: 1, school: "no", why: "Uzak" });
  });

  it("requires an answer only when the question is visible", () => {
    expect(validateAnswers(DEFINITION, { has_kids: false })).toEqual({});
    expect(validateAnswers(DEFINITION, { has_kids: true })).toEqual({ kids: "required" });
    expect(validateAnswers(DEFINITION, { has_kids: true, kids: 2 })).toEqual({ school: "required" });
    expect(validateAnswers(DEFINITION, {})).toEqual({ has_kids: "required" });
  });
});
