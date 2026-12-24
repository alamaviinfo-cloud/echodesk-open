import { getCurrentScope, onScopeDispose, ref, watch, type Ref } from "vue";
import { isClient } from "~/utils/env";

/**
 * Glass motion: a finished count counts up from 0 to its value once,
 * easing out over `duration` ms. Only the shown text moves; the caller keeps the real value for assistive
 * technology (mark the moving number `aria-hidden`). Under reduced motion, without animation frames or for 0 the
 * value is shown at once.
 */
export function useCamCountUp(target: () => number, duration = 700): Readonly<Ref<number>> {
  const shown = ref(0);
  let frame = 0;

  const reduced = () =>
    isClient && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function stop() {
    if (frame && typeof cancelAnimationFrame === "function") cancelAnimationFrame(frame);
    frame = 0;
  }

  function run(to: number) {
    stop();
    if (!isClient || typeof requestAnimationFrame !== "function" || reduced() || to <= 0) {
      shown.value = to;
      return;
    }
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      shown.value = Math.round(to * (1 - (1 - progress) ** 3));
      frame = progress < 1 ? requestAnimationFrame(tick) : 0;
    };
    shown.value = 0;
    frame = requestAnimationFrame(tick);
  }

  watch(target, run, { immediate: true });
  if (getCurrentScope()) onScopeDispose(stop);
  return shown;
}
