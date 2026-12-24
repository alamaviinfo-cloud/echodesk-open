import type { RouteLocationRaw } from "vue-router";

/**
 * Redirect from a route guard to a page that uses a *different layout*.
 *
 * On the first load the server has already rendered the requested page's layout;
 * switching layouts while that markup hydrates makes Vue unmount a half-hydrated
 * tree and the target page renders blank (seen when a guard sent someone
 * from the app shell to a page without it). So during hydration the redirect waits until
 * the app is ready; later navigations redirect right away.
 */
export function redirectAcrossLayouts(target: RouteLocationRaw) {
  const nuxtApp = useNuxtApp();
  if (nuxtApp.isHydrating) {
    onNuxtReady(() => void navigateTo(target, { replace: true }));
    return;
  }
  return navigateTo(target);
}
