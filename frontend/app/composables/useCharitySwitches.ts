import { watch } from "vue";

/**
 * Tenant: counts the active organization's switches while the caller lives, so a request's answer can tell that it
 * outlived one, also after a switch away and back (A → B → A), which comparing ids would miss. `mark()` at the start of
 * a request returns `moved()`, true once any switch happened since.
 */
export function useCharitySwitches() {
  const charity = useCharity();
  let count = 0;
  watch(() => charity.current.value?.id, (id, before) => {
    if (before && id !== before) count++;
  }, { flush: "sync" });
  function mark(): () => boolean {
    const at = count;
    return () => count !== at;
  }
  return { mark };
}
