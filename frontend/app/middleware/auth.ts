/**
 * Route guard for signed-in pages.
 * - Not signed in → login, remembering where the person was headed so sign-in can bring them back.
 * - Signed in without an open organization → `/auth/select-charity`: it opens the person's organization, or says whom to ask.
 * Only runs on the client: the access token lives in browser memory (the auth plugin gets it first).
 * Apply to pages with `definePageMeta({ middleware: "auth" })`.
 */
export default defineNuxtRouteMiddleware((to) => {
  if (import.meta.server) return;

  const keep = to.fullPath && to.fullPath !== "/" && !to.fullPath.startsWith("/auth");
  const query = keep ? { redirect: to.fullPath } : undefined;
  if (!useAuth().isAuthenticated.value) return navigateTo({ path: "/auth/login", query });

  const needsNoCharity = ["/auth/select-charity", "/account"].includes(to.path);
  if (!useCharity().current.value && !needsNoCharity) {
    // That page has its own layout; on a cold start (the installed app opening /today) a plain redirect would break
    // hydration.
    return redirectAcrossLayouts({ path: "/auth/select-charity", query });
  }
});
