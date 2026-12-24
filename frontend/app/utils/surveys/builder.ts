import type {
  Condition, QuestionType, SurveyDefinition, SurveyLang, SurveyOption, SurveyQuestion, SurveySection,
} from "~/types/surveys";
import { ALLOWED_OPS, conditionItems } from "~/utils/surveys/conditions";

/** Question types in the order the builder offers them. */
export const QUESTION_TYPES: QuestionType[] = [
  "short_text", "long_text", "number", "single_choice", "multiple_choice", "dropdown",
  "rating", "likert", "yes_no", "date", "gps", "photo", "signature",
];
export const CHOICE_TYPES: QuestionType[] = ["single_choice", "multiple_choice", "dropdown", "likert"];
export const MEDIA_TYPES: QuestionType[] = ["photo", "signature"];
export const KEY_PATTERN = /^[a-z][a-z0-9_]{0,39}$/;

export const hasOptions = (type: QuestionType) => CHOICE_TYPES.includes(type);

/** A new key unique among every section and question key (stable across versions once saved). */
export function newKey(prefix: "q" | "s", taken: Set<string>): string {
  for (;;) {
    const key = `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
    if (KEY_PATTERN.test(key) && !taken.has(key)) return key;
  }
}

export function allKeys(definition: SurveyDefinition): Set<string> {
  return new Set(definition.sections.flatMap((section) => [section.key, ...section.questions.map((q) => q.key)]));
}

export function nextOptionValue(options: SurveyOption[]): string {
  const used = new Set(options.map((option) => option.value));
  let n = options.length + 1;
  while (used.has(`opt_${n}`)) n += 1;
  return `opt_${n}`;
}

function starterOptions(): SurveyOption[] {
  return [{ value: "opt_1", label: {} }, { value: "opt_2", label: {} }];
}

/** Every field with its default (the server stores the same defaults). */
export function normalizeQuestion(question: Partial<SurveyQuestion> & Pick<SurveyQuestion, "key" | "type">): SurveyQuestion {
  return {
    text: {}, help: {}, required: false, sensitive: false, show_if: null, options: [], min: null, max: null,
    integer: false, scale_min: 1, scale_max: 5, min_label: {}, max_label: {},
    ...question,
  };
}

export function normalizeDefinition(definition: SurveyDefinition | null | undefined): SurveyDefinition {
  return {
    sections: (definition?.sections ?? []).map((section) => ({
      key: section.key,
      title: section.title ?? {},
      description: section.description ?? {},
      show_if: section.show_if ?? null,
      questions: (section.questions ?? []).map((q) => normalizeQuestion(q)),
    })),
  };
}

export function newQuestion(type: QuestionType, taken: Set<string>): SurveyQuestion {
  return normalizeQuestion({ key: newKey("q", taken), type, options: hasOptions(type) ? starterOptions() : [] });
}

export function newSection(taken: Set<string>): SurveySection {
  return { key: newKey("s", taken), title: {}, description: {}, show_if: null, questions: [] };
}

/** A new type keeps the wording, flags and condition; settings that belong to the old type go. */
export function withType(question: SurveyQuestion, type: QuestionType): SurveyQuestion {
  const keepOptions = hasOptions(type) && question.options.length ? question.options : hasOptions(type) ? starterOptions() : [];
  return normalizeQuestion({
    key: question.key, type, text: question.text, help: question.help, required: question.required,
    sensitive: question.sensitive, show_if: question.show_if, options: keepOptions,
  });
}

export function moveItem<T>(list: T[], index: number, delta: number): void {
  const target = index + delta;
  if (target < 0 || target >= list.length) return;
  const [item] = list.splice(index, 1);
  list.splice(target, 0, item!);
}

/** Questions a condition may point at: for a question every one before it, for a section those of earlier sections. */
export function earlierQuestions(definition: SurveyDefinition, sectionIndex: number, questionIndex: number | null): SurveyQuestion[] {
  const out: SurveyQuestion[] = [];
  definition.sections.forEach((section, s) => {
    if (s > sectionIndex) return;
    section.questions.forEach((question, q) => {
      if (s < sectionIndex || (questionIndex !== null && q < questionIndex)) out.push(question);
    });
  });
  return out;
}

export type DefinitionProblem = "textMissing" | "fewOptions" | "optionLabelMissing" | "badScale" | "badRange" | "badCondition" | "mediaNotPublic";

function conditionOk(condition: Condition | null, earlier: SurveyQuestion[]): boolean {
  if (!condition) return true;
  const byKey = new Map(earlier.map((q) => [q.key, q]));
  const items = conditionItems(condition);
  return items.length > 0 && items.length <= 10 && items.every((item) => {
    const target = byKey.get(item.question);
    return !!target && ALLOWED_OPS[target.type].includes(item.op);
  });
}

function questionProblem(question: SurveyQuestion, lang: SurveyLang, earlier: SurveyQuestion[], isPublic: boolean): DefinitionProblem | null {
  if (!question.text[lang]?.trim()) return "textMissing";
  if (hasOptions(question.type)) {
    if (question.options.length < 2) return "fewOptions";
    if (question.options.some((option) => !option.label[lang]?.trim())) return "optionLabelMissing";
  }
  if (question.type === "rating" && !(question.scale_min >= 0 && question.scale_min <= 1 && question.scale_max > question.scale_min && question.scale_max <= 10)) return "badScale";
  if (question.min !== null && question.max !== null && question.min > question.max) return "badRange";
  if (!conditionOk(question.show_if, earlier)) return "badCondition";
  if (isPublic && MEDIA_TYPES.includes(question.type)) return "mediaNotPublic";
  return null;
}

/** What blocks saving, by section or question key (the server checks the same and names the question). */
export function definitionProblems(definition: SurveyDefinition, lang: SurveyLang, isPublic: boolean): Record<string, DefinitionProblem> {
  const problems: Record<string, DefinitionProblem> = {};
  definition.sections.forEach((section, s) => {
    if (!conditionOk(section.show_if, earlierQuestions(definition, s, null))) problems[section.key] = "badCondition";
    section.questions.forEach((question, q) => {
      const problem = questionProblem(question, lang, earlierQuestions(definition, s, q), isPublic);
      if (problem) problems[question.key] = problem;
    });
  });
  return problems;
}
