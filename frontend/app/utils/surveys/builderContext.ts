import { inject, type ComputedRef, type InjectionKey, type Ref } from "vue";
import type { LocalizedText, SurveyDefinition, SurveyLang, SurveyQuestion } from "~/types/surveys";
import type { DefinitionProblem } from "~/utils/surveys/builder";
import { localized } from "~/utils/surveys/text";

/** What every builder piece shares (the draft, the languages, problems to show) without passing it down by hand. */
export interface BuilderContext {
  definition: SurveyDefinition;
  editLang: Ref<SurveyLang>;
  defaultLang: Ref<SurveyLang>;
  /** Problems by section/question key, shown once a save was tried. */
  problems: ComputedRef<Record<string, DefinitionProblem>>;
  /** Special-category words found by the server, by question key. */
  /** A refusal of the last save that named a question: key → message. */
  serverError: Ref<{ key: string; message: string } | null>;
  readonly: ComputedRef<boolean>;
}

export const BUILDER_KEY: InjectionKey<BuilderContext> = Symbol("survey-builder");

export function useBuilder(): BuilderContext {
  const context = inject(BUILDER_KEY);
  if (!context) throw new Error("survey builder context missing");
  return context;
}

/** A question as the builder lists it in pickers: its number and text (edit language, else the default). */
export function questionLabel(question: SurveyQuestion, index: number, lang: SurveyLang, fallback: SurveyLang): string {
  return `${index + 1}. ${localized(question.text, lang, fallback) || question.key}`;
}

export function setText(text: LocalizedText, lang: SurveyLang, value: string): LocalizedText {
  const next = { ...text };
  if (value) next[lang] = value;
  else delete next[lang];
  return next;
}
