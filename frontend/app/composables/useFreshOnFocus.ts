import { onBeforeUnmount, onMounted } from "vue";

const MIN_GAP_MS = 60_000;

/**
 * Asks again when the window comes back into focus, at most once a minute, so what a colleague changed meanwhile shows
 * without a reload.
 */
export function useFreshOnFocus(refresh: () => unknown) {
  let last = Date.now();
  function onFocus() {
    if (Date.now() - last < MIN_GAP_MS) return;
    last = Date.now();
    void refresh();
  }
  onMounted(() => window.addEventListener("focus", onFocus));
  onBeforeUnmount(() => window.removeEventListener("focus", onFocus));
}
