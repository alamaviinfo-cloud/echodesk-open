import { ref } from "vue";
import { swipeAxis, swipeOffset, swipeResult, swipeThreshold, type SwipeAllowed, type SwipeDirection } from "~/utils/swipe";

interface SwipeOptions {
  /** Which directions have an action right now. */
  allowed: () => SwipeAllowed;
  onSwipe: (direction: SwipeDirection) => void;
}

interface Drag {
  x: number;
  y: number;
  id: number;
  width: number;
  lastX: number;
  lastT: number;
  velocity: number;
  axis: "x" | "y" | null;
}

/** After a swipe the finger lifts over a button; that click must not fire too. */
const CLICK_GUARD_MS = 400;

/**
 * Swipe a list row sideways to act on it (touch only — mouse and keyboard use the
 * row's buttons). Bind the handlers on the moving element, give it
 * `touch-action: pan-y` so vertical scrolling stays the browser's, and draw it at
 * `translateX(offset)`; `armed` says which action a release would fire.
 */
export function useSwipeAction(options: SwipeOptions) {
  const offset = ref(0);
  const dragging = ref(false);
  const armed = ref<SwipeDirection | null>(null);
  let drag: Drag | null = null;
  let guardUntil = 0;

  function reset() {
    drag = null;
    dragging.value = false;
    armed.value = null;
    offset.value = 0;
  }

  function onPointerdown(event: PointerEvent) {
    if (event.pointerType !== "touch" || !event.isPrimary) return;
    const width = (event.currentTarget as HTMLElement | null)?.getBoundingClientRect().width || 320;
    drag = { x: event.clientX, y: event.clientY, id: event.pointerId, width, lastX: event.clientX, lastT: event.timeStamp, velocity: 0, axis: null };
  }

  function onPointermove(event: PointerEvent) {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.x;
    if (!drag.axis) {
      drag.axis = swipeAxis(dx, event.clientY - drag.y);
      if (drag.axis === "y") return reset(); // a scroll: leave it to the browser
      if (!drag.axis) return;
      dragging.value = true;
      try {
        (event.currentTarget as HTMLElement | null)?.setPointerCapture?.(event.pointerId);
      } catch {
        // The pointer is already gone (or synthetic); the drag still works without capture.
      }
    }
    const dt = event.timeStamp - drag.lastT;
    if (dt > 0) drag.velocity = (event.clientX - drag.lastX) / dt;
    drag.lastX = event.clientX;
    drag.lastT = event.timeStamp;
    const threshold = swipeThreshold(drag.width);
    offset.value = swipeOffset(dx, threshold, options.allowed());
    armed.value = swipeResult(dx, threshold, 0, options.allowed());
  }

  function onPointerup(event: PointerEvent) {
    if (!drag || event.pointerId !== drag.id) return;
    const swiped = drag.axis === "x";
    const result = swiped ? swipeResult(event.clientX - drag.x, swipeThreshold(drag.width), drag.velocity, options.allowed()) : null;
    if (swiped) guardUntil = Date.now() + CLICK_GUARD_MS;
    reset();
    if (result) options.onSwipe(result);
  }

  /** Bind with `@click.capture`: swallows the click that ends a swipe. */
  function onClickCapture(event: Event) {
    if (Date.now() >= guardUntil) return;
    event.stopPropagation();
    event.preventDefault();
  }

  return { offset, dragging, armed, onPointerdown, onPointermove, onPointerup, onPointercancel: reset, onClickCapture };
}
