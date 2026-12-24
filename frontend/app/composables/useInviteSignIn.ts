/**
 * "I already have an account" on the invitation page. Returns ""
 * when signed in, else the message to show; null when a 2FA account was sent to the code page,
 * which brings it back to this invitation afterwards. Never throws.
 */
export function useInviteSignIn() {
  const auth = useAuth();
  const route = useRoute();
  const { t } = useI18n();

  return async function signIn(email: string, password: string): Promise<string | null> {
    try {
      if (await auth.login(email.trim(), password)) return "";
      if (auth.twoFactorTicket.value) {
        await navigateTo({ path: "/auth/two-factor", query: { redirect: route.fullPath } });
        return null;
      }
      return auth.loginError.value === "rate_limited" ? t("auth.tooManyAttempts") : t("auth.invalidCredentials");
    } catch {
      return t("errors.network");
    }
  };
}
