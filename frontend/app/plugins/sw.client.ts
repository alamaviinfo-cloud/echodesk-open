import { captureInstallPrompt } from "~/composables/useInstallPrompt";
import { registerServiceWorker, serviceWorkerWanted, unregisterServiceWorkers } from "~/utils/pwa";

/**
 * Installed-app wiring, as early as possible on the client: captures the browser's install prompt (fired once, soon
 * after load) for `AppInstallCard`, and registers `public/sw.js`: always in production; in dev only after `?sw=1`
 * (remembered, `?sw=0` unregisters), so hot reload is left alone.
 */
export default defineNuxtPlugin({
  name: "pwa",
  enforce: "pre",
  setup() {
    captureInstallPrompt();
    if (!("serviceWorker" in navigator)) return;

    const search = window.location.search;
    if (import.meta.dev && new URLSearchParams(search).get("sw") === "0") void unregisterServiceWorkers();
    if (serviceWorkerWanted(import.meta.dev, search)) void registerServiceWorker().catch(() => undefined);
  },
});
