import { computed } from "vue";

/**
 * The product's name — one brand for every organization type, never a tenant's name.
 *
 * Configured once through NUXT_PUBLIC_APP_NAME / NUXT_PUBLIC_APP_SHORT_NAME (runtime config
 * `appName` / `appShortName`); while those are unset, the wording from i18n applies
 * (`common.appName`, `brand.shortName`). Components show the name through this, never as
 * a hard-coded string.
 */
export function useBrand() {
  const config = useRuntimeConfig();
  const { t } = useI18n();

  const configured = (key: "appName" | "appShortName") => String(config.public[key] ?? "").trim();

  const name = computed(() => configured("appName") || t("common.appName"));
  const shortName = computed(() => configured("appShortName") || t("brand.shortName"));

  return { name, shortName };
}
