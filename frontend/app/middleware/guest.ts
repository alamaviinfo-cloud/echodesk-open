/**
 * Route guard: redirects authenticated users away from the login pages.
 * Only runs on client — the access token lives in browser memory (the auth plugin gets it first).
 * Apply to auth pages with `definePageMeta({ middleware: 'guest' })`.
 */
export default defineNuxtRouteMiddleware(() => {
  if (import.meta.server) return;

  const auth = useAuth();
  if (auth.isAuthenticated.value) {
    return navigateTo("/today");
  }
});
