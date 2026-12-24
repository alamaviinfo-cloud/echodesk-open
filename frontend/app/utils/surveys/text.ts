import type { LocalizedText, SurveyLang } from "~/types/surveys";

export const SURVEY_LANGS: readonly SurveyLang[] = ["tr", "en", "ar"];

export const isSurveyLang = (value: unknown): value is SurveyLang =>
  typeof value === "string" && (SURVEY_LANGS as readonly string[]).includes(value);

/** Arabic renders right to left, whatever the app's own language is. */
export const dirOfLang = (lang: SurveyLang): "rtl" | "ltr" => (lang === "ar" ? "rtl" : "ltr");

/** A survey text in `lang`, falling back to the survey's default language when that one is empty. */
export function localized(text: LocalizedText | null | undefined, lang: SurveyLang, fallback: SurveyLang): string {
  const own = text?.[lang]?.trim();
  if (own) return text![lang]!;
  return text?.[fallback] ?? "";
}

/** Any text at all (default language first): list rows and record previews that have no survey language chosen. */
export function anyText(text: LocalizedText | null | undefined, preferred: SurveyLang, fallback: SurveyLang): string {
  return localized(text, preferred, fallback) || SURVEY_LANGS.map((lang) => text?.[lang] ?? "").find(Boolean) || "";
}

/** The app's UI language as a survey language (the staff screens show survey texts in it when filled). */
export function uiSurveyLang(locale: string): SurveyLang {
  const code = locale.slice(0, 2);
  return isSurveyLang(code) ? code : "en";
}
