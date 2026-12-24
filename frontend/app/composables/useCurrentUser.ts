import { isClient } from "~/utils/env";
import type { AccountLocale } from "~/utils/uiLocales";

/** The `/auth/me` request in flight in this tab (never shared between server requests). */
let pending: Promise<CurrentUser | null> | null = null;

export interface CurrentUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone: string;
  email_verified?: boolean;
  two_factor_enabled?: boolean;
  /** Owners without two-step sign-in: the layout suggests turning it on. */
  two_factor_recommended?: boolean;
  /** The app's language chosen on the account; "" follows the organization's. */
  locale?: AccountLocale;
}

/**
 * The signed-in person (name, e-mail) for the header and account page.
 * Fetched once per session; `refresh` after the profile changes.
 */
export function useCurrentUser() {
  const user = useState<CurrentUser | null>("auth:user", () => null);
  const api = useApi();

  async function refresh() {
    try {
      user.value = await api.get<CurrentUser>("/auth/me");
    } catch {
      user.value = null;
    }
    return user.value;
  }

  /** The header, a layout and the colour-mode plugin all ask on first load: they share one request. */
  async function ensure() {
    if (user.value) return user.value;
    if (!isClient) return refresh();
    pending ??= refresh().finally(() => { pending = null; });
    return pending;
  }

  const initials = computed(() => {
    const u = user.value;
    if (!u) return "";
    const parts = [u.first_name, u.last_name].filter(Boolean);
    const source = parts.length ? parts.map((p) => p[0]).join("") : u.email[0] ?? "";
    return source.slice(0, 2).toUpperCase();
  });

  return { user, initials, refresh, ensure };
}
