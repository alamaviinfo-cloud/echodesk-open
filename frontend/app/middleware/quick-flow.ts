import { hasPagePermission } from "~/utils/pageRegistry";
import { findQuickAction } from "~/utils/quickActions";

/**
 * Quick field flows (`/quick/<flow>`) reached by address with a role or module that cannot use them open "no access"
 * instead of a flow whose save would only answer 403. The rule is the flow's own entry in `QUICK_ACTIONS`; the
 * backend stays the real check.
 */
export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return;
  const action = findQuickAction(to.path.replace(/^\/quick\//, "").split("/")[0] ?? "");
  const charity = useCharity();
  // Permissions not loaded yet: let the page and the backend decide.
  if (!action || !charity.current.value || !charity.permissions.value) return;

  if (!hasPagePermission(action, charity)) return navigateTo({ path: "/no-access", query: { from: to.path } });
  if (!action.module) return;
  const modules = useModules();
  await modules.ensure();
  if (!modules.hasModule(action.module)) return navigateTo({ path: "/no-access", query: { module: action.module } });
});
