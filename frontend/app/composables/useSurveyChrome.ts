import { inject, provide, watch, type InjectionKey } from "vue";
import type { SurveyLang } from "~/types/surveys";

export type SurveyTranslate = (key: string, params?: Record<string, unknown>) => string;

const KEY: InjectionKey<SurveyTranslate> = Symbol("survey-chrome");

interface ChromeI18n {
  t: (key: string, params?: Record<string, unknown>, options?: { locale?: string }) => string;
  locale: { value: string };
  loadLocaleMessages?: (locale: string) => Promise<void>;
}

/**
 * The renderer's own words (Next, Required, Take location…) in the language the form is filled in, which may
 * differ from the app's (a Turkish enumerator collecting in Arabic): the person answering reads them. The
 * language's messages are loaded on demand; until then vue-i18n falls back as usual.
 */
export function provideSurveyChrome(lang: () => SurveyLang): SurveyTranslate {
  const i18n = useI18n() as unknown as ChromeI18n;
  watch(lang, (code) => {
    if (code !== i18n.locale.value) void i18n.loadLocaleMessages?.(code)?.catch?.(() => {});
  }, { immediate: true });
  const translate: SurveyTranslate = (key, params) => {
    if (lang() !== i18n.locale.value) return i18n.t(key, params ?? {}, { locale: lang() });
    return params ? i18n.t(key, params) : i18n.t(key);
  };
  provide(KEY, translate);
  return translate;
}

/** The renderer's translator (outside a renderer: the app language). */
export function useSurveyChrome(): SurveyTranslate {
  const fallback = useI18n() as unknown as ChromeI18n;
  return inject(KEY, (key: string, params?: Record<string, unknown>) => (params ? fallback.t(key, params) : fallback.t(key)));
}
