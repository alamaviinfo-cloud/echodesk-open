import { getCurrentScope, onScopeDispose, readonly, ref, type Ref } from "vue";
import { isClient } from "~/utils/env";

/** Live `matchMedia` result, e.g. `useMediaQuery(mediaBelow("md"))` (widths only through `utils/breakpoints.ts`); false on the server. */
export function useMediaQuery(query: string): Readonly<Ref<boolean>> {
  const matches = ref(false);
  if (!isClient || typeof window.matchMedia !== "function") return readonly(matches);
  const list = window.matchMedia(query);
  matches.value = list.matches;
  const onChange = (event: MediaQueryListEvent) => (matches.value = event.matches);
  list.addEventListener("change", onChange);
  if (getCurrentScope()) onScopeDispose(() => list.removeEventListener("change", onChange));
  return readonly(matches);
}
