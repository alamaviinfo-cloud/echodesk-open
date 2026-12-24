import type { MediaAnswerOut, QuestionType, SurveyLang, SurveyQuestion } from "~/types/surveys";
import { isGpsValue } from "~/utils/surveys/answers";
import { localized } from "~/utils/surveys/text";

export const isHiddenAnswer = (value: unknown): value is { hidden: true } =>
  !!value && typeof value === "object" && (value as { hidden?: unknown }).hidden === true;

export const isMediaOut = (value: unknown): value is MediaAnswerOut =>
  !!value && typeof value === "object" && typeof (value as { media_id?: unknown }).media_id === "string";

export const osmLink = (lat: number, lng: number) => `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=16/${lat}/${lng}`;

interface Wording {
  t: (key: string) => string;
  number: (value: number, decimals?: number) => string;
  date: (value: string) => string;
}

/**
 * An answer as one line of text for tables and previews: option labels instead of values (from the definition when
 * known), Yes/No, formatted numbers and dates. Media and hidden answers are drawn by the caller.
 */
export function answerText(value: unknown, type: QuestionType, question: SurveyQuestion | null, lang: SurveyLang, fallback: SurveyLang, wording: Wording): string {
  if (value === null || value === undefined || value === "") return "";
  const label = (option: unknown) => {
    const found = question?.options.find((o) => o.value === option);
    return found ? localized(found.label, lang, fallback) || String(option) : String(option);
  };
  if (Array.isArray(value)) return value.map(label).join(", ");
  if (type === "yes_no" || typeof value === "boolean") return wording.t(value ? "surveys.renderer.yes" : "surveys.renderer.no");
  if (typeof value === "number") return wording.number(value, Number.isInteger(value) ? 0 : 2);
  if (type === "date" && typeof value === "string") return wording.date(value);
  if (isGpsValue(value)) return `${wording.number(value.lat, 5)}, ${wording.number(value.lng, 5)}`;
  if (typeof value === "string") return question?.options.length ? label(value) : value;
  return "";
}
