import { onBeforeUnmount, ref, watch, type Ref } from "vue";
import { canStartPull, gestureDirection, pullDistance, PTR_HOLD, shouldRefresh } from "~/utils/pullToRefresh";

/**
 * Touch-only pull-to-refresh on a scroll box (the app shell's <main>): pulling
 * down while it is at the top shows an indicator; releasing past the threshold
 * runs `onRefresh` while the indicator holds. Mouse and pen input never pull.
 */
export function usePullToRefresh(scroller: Ref<HTMLElement | null>, onRefresh: () => Promise<unknown>) {
  const distance = ref(0);
  const pulling = ref(false);
  const refreshing = ref(false);
  let start: { x: number; y: number } | null = null;
  let decided = false;

  function reset() {
    start = null;
    decided = false;
    pulling.value = false;
  }

  function onStart(event: TouchEvent) {
    const el = scroller.value;
    if (!el || refreshing.value || event.touches.length !== 1 || !canStartPull(event.target, el)) return;
    const touch = event.touches[0]!;
    start = { x: touch.clientX, y: touch.clientY };
    decided = false;
  }

  function onMove(event: TouchEvent) {
    if (!start) return;
    const touch = event.touches[0]!;
    const dx = touch.clientX - start.x;
    const dy = touch.clientY - start.y;
    if (!decided) {
      const direction = gestureDirection(dx, dy);
      if (!direction) return;
      decided = true;
      if (direction === "other" || (scroller.value?.scrollTop ?? 0) > 0) return reset();
      pulling.value = true;
    }
    // Our gesture now: stop the scroller's own rubber band (iOS) from fighting it.
    if (event.cancelable) event.preventDefault();
    distance.value = pullDistance(dy);
  }

  async function onEnd() {
    if (!pulling.value) return reset();
    const release = distance.value;
    reset();
    if (!shouldRefresh(release)) {
      distance.value = 0;
      return;
    }
    refreshing.value = true;
    distance.value = PTR_HOLD;
    try {
      await onRefresh();
    } finally {
      refreshing.value = false;
      distance.value = 0;
    }
  }

  // touchmove is not passive: a pull must be able to cancel the native scroll.
  const listeners: Array<[keyof HTMLElementEventMap, (event: TouchEvent) => void, AddEventListenerOptions]> = [
    ["touchstart", onStart, { passive: true }],
    ["touchmove", onMove, { passive: false }],
    ["touchend", onEnd, {}],
    ["touchcancel", onEnd, {}],
  ];

  function bind(el: HTMLElement, on: boolean) {
    for (const [type, handler, options] of listeners) {
      if (on) el.addEventListener(type, handler as EventListener, options);
      else el.removeEventListener(type, handler as EventListener, options);
    }
  }

  watch(scroller, (el, old) => {
    if (old) bind(old, false);
    if (el) bind(el, true);
  }, { immediate: true });
  onBeforeUnmount(() => scroller.value && bind(scroller.value, false));

  return { distance, pulling, refreshing };
}
