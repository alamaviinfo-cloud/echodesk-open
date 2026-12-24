import {
  APPLICATION_LANGUAGES,
  type ApplicationLanguage,
  type FieldTranslation,
  type FormTranslation,
} from "~/types/applications";

/**
 * A form is written in one language (`ApplicationForm.language`); its `translations` hold the other two, for the
 * form's texts and for each question (backend `apps/applications/translations.py`). The builder edits option labels
 * keyed by the option's value, so adding, removing or reordering options never shifts a label onto another option;
 * the payload turns them back into lists in the options' order. Only labels change: an answer always holds one of the
 * canonical `options`.
 */

export type Lang = ApplicationLanguage;
export const LANGS = APPLICATION_LANGUAGES;
/** Arabic pages read right to left. */
export const dirOf = (lang: string): "rtl" | "ltr" => (lang === "ar" ? "rtl" : "ltr");
export const isLang = (value: unknown): value is Lang => typeof value === "string" && (LANGS as readonly string[]).includes(value);

export interface FieldTexts {
  label: string;
  help_text: string;
  /** Option value → its label in this language. */
  options: Record<string, string>;
}
export type FieldTextsByLang = Record<Lang, FieldTexts>;
export type FormTexts = Required<FormTranslation>;
export type FormTextsByLang = Record<Lang, FormTexts>;

const FORM_KEYS = ["title", "intro", "thank_you_text", "consent_text"] as const;

export function otherLanguages(base: Lang): Lang[] {
  return LANGS.filter((lang) => lang !== base);
}

const text = (value: unknown) => (typeof value === "string" ? value : "");

export function formTextsOf(translations?: Partial<Record<Lang, FormTranslation>> | null): FormTextsByLang {
  const one = (lang: Lang): FormTexts => ({
    title: text(translations?.[lang]?.title),
    intro: text(translations?.[lang]?.intro),
    thank_you_text: text(translations?.[lang]?.thank_you_text),
    consent_text: text(translations?.[lang]?.consent_text),
  });
  return { tr: one("tr"), en: one("en"), ar: one("ar") };
}

export function fieldTextsOf(field: { options: string[]; translations?: Partial<Record<Lang, FieldTranslation>> }): FieldTextsByLang {
  const one = (lang: Lang): FieldTexts => {
    const entry = field.translations?.[lang];
    const labels = entry?.options ?? [];
    const options: Record<string, string> = {};
    // Labels belong to the options only when the lists line up (the backend's own rule).
    if (labels.length === field.options.length) field.options.forEach((value, i) => (options[value] = text(labels[i])));
    return { label: text(entry?.label), help_text: text(entry?.help_text), options };
  };
  return { tr: one("tr"), en: one("en"), ar: one("ar") };
}

export const emptyFieldTexts = (): FieldTextsByLang => fieldTextsOf({ options: [] });

/** The labels of one language in the options' order ("" where none is written). */
export function optionLabels(options: readonly string[], texts: FieldTexts | undefined): string[] {
  return options.map((value) => (texts?.options[value] ?? "").trim());
}

/** Some option labels written but not all: the server refuses that (`option_translations_mismatch`). */
export function optionsIncomplete(options: readonly string[], texts: FieldTexts | undefined): boolean {
  const labels = optionLabels(options, texts);
  return labels.some(Boolean) && !labels.every(Boolean);
}

/**
 * A question's `translations` for the API: the other languages only, trimmed, empty ones left out. Fixed choices of a
 * standard field (gender…) get their labels from the server, so none are sent for them.
 */
export function fieldTranslationsPayload(
  options: readonly string[],
  texts: FieldTextsByLang | undefined,
  base: Lang,
  fixedChoices: boolean,
): Partial<Record<Lang, FieldTranslation>> {
  const out: Partial<Record<Lang, FieldTranslation>> = {};
  for (const lang of otherLanguages(base)) {
    const own = texts?.[lang];
    const entry: FieldTranslation = {};
    if (own?.label.trim()) entry.label = own.label.trim();
    if (own?.help_text.trim()) entry.help_text = own.help_text.trim();
    const labels = fixedChoices ? [] : optionLabels(options, own);
    if (labels.some(Boolean)) entry.options = labels;
    if (Object.keys(entry).length) out[lang] = entry;
  }
  return out;
}

export function formTranslationsPayload(texts: FormTextsByLang, base: Lang): Partial<Record<Lang, FormTranslation>> {
  const out: Partial<Record<Lang, FormTranslation>> = {};
  for (const lang of otherLanguages(base)) {
    const entry: FormTranslation = {};
    for (const key of FORM_KEYS) {
      const value = texts[lang][key].trim();
      if (value) entry[key] = value;
    }
    if (Object.keys(entry).length) out[lang] = entry;
  }
  return out;
}
