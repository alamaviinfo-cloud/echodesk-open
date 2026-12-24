import { computed, type ComputedRef } from "vue";

/** Locales written right to left (Arabic; nuxt.config's `dir: "rtl"` says the same). */
export const RTL_LOCALES: readonly string[] = ["ar"];

export type TextDir = "ltr" | "rtl";

/** A locale code's writing direction ("ar-SA" counts as "ar"). */
export function dirOf(code: string | null | undefined): TextDir {
  const base = String(code ?? "").toLowerCase().split("-")[0] ?? "";
  return RTL_LOCALES.includes(base) ? "rtl" : "ltr";
}

/**
 * The active locale's direction, for `<html dir>` (app.vue) and the shells that also mark their own root
 * (the volunteer area): the locale's configured `dir`, else derived from its code.
 */
export function useLocaleDir(): ComputedRef<TextDir> {
  const i18n = useI18n() as { locale: { value: string }; localeProperties?: { value?: { dir?: string } } };
  return computed(() => {
    const configured = i18n.localeProperties?.value?.dir;
    return configured === "rtl" || configured === "ltr" ? configured : dirOf(i18n.locale.value);
  });
}
