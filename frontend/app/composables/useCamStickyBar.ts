import { computed, type ComputedRef } from "vue";

/** The class a sticky save/action bar adds (`.cam-stickybar` in cam.css). */
export function useCamStickyBar(): ComputedRef<string> {
  return computed(() => "cam-stickybar");
}
