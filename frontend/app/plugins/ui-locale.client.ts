import { watch } from "vue";
import type { Charity } from "~/types";
import type { CurrentUser } from "~/composables/useCurrentUser";
import { pickUiLocale } from "~/utils/uiLocales";

/**
 * Once the account is known, the app speaks its language: the account's, else the organization's default, else English.
 * Applied on sign-in, on an organization switch and when either choice changes; the `charity_locale` cookie only caches
 * it for the next first paint. Before the sign-in the browser's language and that cookie decide. Arabic, chosen on this
 * device, stays: the account cannot hold it.
 */
export default defineNuxtPlugin({
  name: "ui-locale",
  setup() {
    const user = useState<CurrentUser | null>("auth:user", () => null);
    const charity = useState<Charity | null>("charity:current", () => null);
    const i18n = useNuxtApp().$i18n;

    async function apply() {
      const account = user.value?.locale;
      // Signed out, or nothing chosen and no organization open yet: keep what is on.
      if (!user.value || (!account && !charity.value) || i18n.locale.value === "ar") return;
      const target = pickUiLocale(account, charity.value?.default_locale);
      if (i18n.locale.value !== target) await i18n.setLocale(target);
    }

    const stop = watch(
      () => [user.value?.id, user.value?.locale, charity.value?.id, charity.value?.default_locale],
      () => void apply(),
      { immediate: true },
    );
    if (import.meta.hot) import.meta.hot.dispose(stop);
  },
});
