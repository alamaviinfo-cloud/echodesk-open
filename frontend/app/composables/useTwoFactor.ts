import type { AuthTokens, TwoFactorSetup, TwoFactorStatus } from "~/types/account";

/**
 * The signed-in person's two-factor sign-in (authenticator app + recovery codes):
 * status, enrolment (`start` → QR, `confirm` → recovery codes shown once), `disable`
 * and new recovery codes — the last two need a current code.
 *
 * Turning 2FA on or off ends every other session (the token version moves on): the server answers
 * with a fresh token pair for this one, which is stored at once or the next request would sign out.
 */
export function useTwoFactor() {
  const api = useApi();
  const status = ref<TwoFactorStatus | null>(null);
  const loading = ref(false);
  const loadFailed = ref(false);

  async function load() {
    loading.value = true;
    loadFailed.value = false;
    try {
      status.value = await api.get<TwoFactorStatus>("/auth/two-factor/status");
    } catch {
      loadFailed.value = true;
    } finally {
      loading.value = false;
    }
  }

  const start = (password: string) => api.post<TwoFactorSetup>("/auth/two-factor/setup", { password });

  function keepSession(tokens: AuthTokens | null | undefined) {
    if (tokens?.access_token) useAuth().setTokens(tokens);
  }

  async function confirm(code: string): Promise<string[]> {
    const { recovery_codes, tokens } = await api.post<{ recovery_codes: string[]; tokens?: AuthTokens | null }>("/auth/two-factor/confirm", { code });
    keepSession(tokens);
    await load();
    return recovery_codes;
  }

  async function disable(code: string) {
    keepSession(await api.post<AuthTokens | null>("/auth/two-factor/disable", { code }));
    await load();
  }

  async function regenerateRecoveryCodes(code: string): Promise<string[]> {
    const { recovery_codes } = await api.post<{ recovery_codes: string[] }>("/auth/two-factor/recovery-codes", { code });
    await load();
    return recovery_codes;
  }

  return { status, loading, loadFailed, load, start, confirm, disable, regenerateRecoveryCodes };
}
