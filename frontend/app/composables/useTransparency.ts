import { applyReduceTransparency, REDUCE_TRANSPARENCY_CLASS, TRANSPARENCY_KEY_PREFIX } from "~/utils/cam";
import { COLOR_USER_KEY } from "~/utils/colorMode";
import { isClient } from "~/utils/env";

/**
 * The account's "Reduce transparency" on this device (next to the colour mode): Cam's glass turns opaque. Only
 * Chrome has the OS setting (`prefers-reduced-transparency`), so the app needs its own. The head script applies
 * the stored choice before paint (utils/cam.ts); this reads and changes it.
 */
export function useTransparency() {
  const user = useState<{ id: string } | null>("auth:user", () => null);
  const reduce = useState<boolean>("appearance:reduce-transparency", () =>
    isClient && document.documentElement.classList.contains(REDUCE_TRANSPARENCY_CLASS));

  function storageKey(): string {
    let id = user.value?.id ?? null;
    try { id ||= localStorage.getItem(COLOR_USER_KEY); } catch { /* Private browsing. */ }
    return TRANSPARENCY_KEY_PREFIX + (id || "guest");
  }

  function setReduce(value: boolean) {
    reduce.value = value;
    try {
      if (value) localStorage.setItem(storageKey(), "reduce");
      else localStorage.removeItem(storageKey());
    } catch { /* The current page still follows the choice. */ }
    applyReduceTransparency(document, value);
  }

  return { reduce: computed(() => reduce.value), setReduce };
}
