import type { CurrentUser } from "~/composables/useCurrentUser";
import { pickUiLocale, type AccountLocale, type UiLocale } from "~/utils/uiLocales";

/**
 * The app's language belongs to the account, not to the browser. `choose` switches the screen at once and saves the
 * choice on the account; the account page saves it with the profile form instead. Arabic is a choice of this device
 * only (the language cookie): the account cannot hold it.
 */
export function useAccountLocale() {
  const { setLocale } = useI18n();
  const api = useApi();
  const toast = useToast();
  const user = useState<CurrentUser | null>("auth:user", () => null);
  const charity = useCharity();

  /** What the account's choice resolves to here: its own language, else this organization's, else English. */
  function resolve(account: AccountLocale | undefined) {
    return pickUiLocale(account, charity.current.value?.default_locale);
  }

  async function choose(code: UiLocale) {
    await setLocale(code);
    if (code === "ar" || !user.value || user.value.locale === code) return;
    try {
      user.value = await api.patch<CurrentUser>("/auth/me", { locale: code });
    } catch (err) {
      toast.error(api.resolveError(err));
    }
  }

  return { choose, resolve };
}
