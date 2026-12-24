import { findPageRule } from "~/utils/pageRegistry";

/**
 * A page of a module that is off opens the "no access" page, which says so, instead of a screen full of 403s.
 * A UX guard: the backend refuses the module's requests itself.
 */
export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return;
  const rule = findPageRule(to.path);
  if (!rule?.module) return;
  if (!useAuth().isAuthenticated.value || !useCharity().current.value) return;

  const modules = useModules();
  await modules.ensure();
  if (modules.hasModule(rule.module)) return;
  return navigateTo({ path: "/no-access", query: { module: rule.module } });
});
