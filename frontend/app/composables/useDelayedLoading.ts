import { onScopeDispose, readonly, ref, toValue, watch, type MaybeRefOrGetter } from "vue";

/** No skeleton before 200 ms; once one shows it stays at least 400 ms. */
export const SKELETON_DELAY_MS = 200;
export const SKELETON_MIN_MS = 400;

/**
 * Whether a skeleton should stand in for the content. The first 200 ms are invisible in CSS (`.skeleton-delay`
 * fades the skeleton in after the delay), so a fast load never shows one; a load that outlasts the delay keeps the
 * skeleton until it has been on screen for the minimum, so it never blinks. With `firstOnly`, a reload after the
 * first one keeps the content on screen instead of swapping it back for a skeleton.
 */
export function useDelayedLoading(loading: MaybeRefOrGetter<boolean>, options: { firstOnly?: boolean } = {}) {
  const show = ref(toValue(loading));
  let startedAt = show.value ? Date.now() : 0;
  let loadedOnce = false;
  let timer: ReturnType<typeof setTimeout> | undefined;

  function hide() {
    const elapsed = Date.now() - startedAt;
    const hold = elapsed < SKELETON_DELAY_MS ? 0 : SKELETON_DELAY_MS + SKELETON_MIN_MS - elapsed;
    if (hold <= 0) show.value = false;
    else timer = setTimeout(() => (show.value = false), hold);
  }

  watch(() => toValue(loading), (on) => {
    clearTimeout(timer);
    if (!on) {
      loadedOnce = true;
      if (show.value) hide();
      return;
    }
    if (options.firstOnly && loadedOnce) return;
    if (!show.value) startedAt = Date.now();
    show.value = true;
  });
  onScopeDispose(() => clearTimeout(timer));

  return readonly(show);
}
