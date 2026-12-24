import { computed, onBeforeUnmount, ref, watch, type Ref } from "vue";
import { canDragSheet, shouldDismissSheet } from "~/utils/sheetDrag";

type DismissRule = (dy: number, elapsedMs: number, sheetHeight: number) => boolean;

interface SheetDragOptions {
  /** Checked when a touch starts (e.g. only on phones). */
  enabled: () => boolean;
  /**
   * The sheet was swiped down far enough. Return true when it is closing (it then
   * slides out from where the finger left it), false to spring back (e.g. the
   * dirty guard is about to ask first).
   */
  onDismiss: () => boolean;
  /** When a release closes the sheet; default `shouldDismissSheet` (the glass design passes `shouldDismissCamSheet`). */
  dismissRule?: DismissRule;
}

/**
 * Swipe-down-to-close for a bottom sheet panel: the panel follows the finger,
 * then closes or springs back. Bind `style` on the panel.
 */
export function useSheetDrag(panel: Ref<HTMLElement | null>, options: SheetDragOptions) {
  const offset = ref(0);
  const dragging = ref(false);
  /** Springing back or sliding out after the finger lifted. */
  const settling = ref(false);
  let start: { y: number; at: number } | null = null;
  let settleTimer: ReturnType<typeof setTimeout> | undefined;

  function reset() {
    clearTimeout(settleTimer);
    start = null;
    dragging.value = false;
    settling.value = false;
    offset.value = 0;
  }

  function onStart(event: TouchEvent) {
    const el = panel.value;
    if (!el || event.touches.length !== 1 || !options.enabled() || !canDragSheet(event.target, el)) return;
    start = { y: event.touches[0]!.clientY, at: Date.now() };
  }

  function onMove(event: TouchEvent) {
    if (!start) return;
    const dy = event.touches[0]!.clientY - start.y;
    if (!dragging.value) {
      if (Math.abs(dy) < 6) return;
      // Upwards is the content scrolling, not a drag.
      if (dy < 0) return void (start = null);
      dragging.value = true;
    }
    if (event.cancelable) event.preventDefault();
    offset.value = Math.max(0, dy);
  }

  function onEnd() {
    if (!start || !dragging.value) return void (start = null);
    const height = panel.value?.offsetHeight ?? 0;
    const dismiss = (options.dismissRule ?? shouldDismissSheet)(offset.value, Date.now() - start.at, height);
    start = null;
    dragging.value = false;
    settling.value = true;
    offset.value = dismiss && options.onDismiss() ? height : 0;
    clearTimeout(settleTimer);
    settleTimer = setTimeout(() => (settling.value = false), 250);
  }

  const listeners: Array<[keyof HTMLElementEventMap, (event: TouchEvent) => void, AddEventListenerOptions]> = [
    ["touchstart", onStart, { passive: true }],
    ["touchmove", onMove, { passive: false }],
    ["touchend", onEnd, {}],
    ["touchcancel", onEnd, {}],
  ];

  function bind(el: HTMLElement, on: boolean) {
    for (const [type, handler, opts] of listeners) {
      if (on) el.addEventListener(type, handler as EventListener, opts);
      else el.removeEventListener(type, handler as EventListener, opts);
    }
  }

  watch(panel, (el, old) => {
    if (old) bind(old, false);
    if (el) bind(el, true);
    // A reopened sheet starts in place.
    if (!el) reset();
  }, { immediate: true });
  onBeforeUnmount(() => {
    clearTimeout(settleTimer);
    if (panel.value) bind(panel.value, false);
  });

  /** Inline transform only while dragged or springing; the CSS enter/leave transitions own the rest. */
  const style = computed(() => {
    if (!offset.value && !dragging.value && !settling.value) return undefined;
    return {
      transform: `translateY(${offset.value}px)`,
      transition: dragging.value ? "none" : "transform var(--dur-base) var(--ease-out)",
    };
  });

  return { offset, dragging, style, reset };
}
