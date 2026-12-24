/**
 * Signs the app in before any page renders: the refresh cookie yields an access token (kept in memory only), then the
 * organization with the modules the menu and guards need.
 */
export default defineNuxtPlugin(async () => {
  const auth = useAuth();
  await auth.hydrate();
  if (!auth.isAuthenticated.value) return;
  await useCharity().hydrate();
});
