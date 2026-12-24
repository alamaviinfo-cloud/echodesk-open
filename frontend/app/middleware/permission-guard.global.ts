import { findPageRule, hasPagePermission } from "~/utils/pageRegistry";

/**
 * Pages reached by address (bookmark, shared link) that the person's role cannot use open the "no access" page instead
 * of a screen of failing requests. The rule is the page's entry in `PAGE_REGISTRY`, the one link checks use too.
 * A UX guard: the backend is the real check.
 */
export default defineNuxtRouteMiddleware((to) => {
  if (import.meta.server || to.path === "/no-access") return;
  const charity = useCharity();
  // Permissions not loaded yet (or no organization): let the page and the backend decide.
  if (!charity.current.value || !charity.permissions.value) return;
  const rule = findPageRule(to.path);
  if (rule && !hasPagePermission(rule, charity)) return navigateTo({ path: "/no-access", query: { from: to.path } });
});
