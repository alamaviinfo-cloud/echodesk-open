/**
 * Pull-to-refresh maths and the "may a pull start here?" rule, kept free of DOM
 * events so they can be tested. `usePullToRefresh` wires them to touch events.
 */

/** Indicator travel (px) that triggers a refresh on release. */
export const PTR_THRESHOLD = 72;
/** The indicator never travels further than this. */
export const PTR_MAX = 120;
/** Where the indicator rests while the refresh runs. */
export const PTR_HOLD = 56;
/** Finger travel before a gesture counts as a pull (or a sideways swipe). */
export const PTR_SLOP = 8;

/** Finger travel → indicator travel: follows at half speed, resists past the threshold. */
export function pullDistance(fingerDy: number): number {
  if (fingerDy <= 0) return 0;
  const follow = fingerDy / 2;
  const resisted = follow <= PTR_THRESHOLD ? follow : PTR_THRESHOLD + (follow - PTR_THRESHOLD) * 0.4;
  return Math.min(PTR_MAX, Math.round(resisted));
}

/** 0…1 towards the threshold (drives the arrow's rotation and opacity). */
export function pullProgress(distance: number): number {
  return Math.max(0, Math.min(1, distance / PTR_THRESHOLD));
}

export function shouldRefresh(distance: number): boolean {
  return distance >= PTR_THRESHOLD;
}

/**
 * First clear movement decides the gesture: down → pull, sideways → leave it to
 * horizontal scrollers and swipes; up → normal scrolling.
 */
export function gestureDirection(dx: number, dy: number): "pull" | "other" | null {
  if (Math.abs(dx) < PTR_SLOP && Math.abs(dy) < PTR_SLOP) return null;
  return dy > 0 && dy > Math.abs(dx) ? "pull" : "other";
}

/** The element has its own vertical scrollbar (content taller than the box, overflow auto/scroll). */
export function scrollsVertically(el: Element): boolean {
  if (el.scrollHeight <= el.clientHeight + 1) return false;
  const overflowY = getComputedStyle(el).overflowY;
  return overflowY === "auto" || overflowY === "scroll";
}

/**
 * A pull may start only when the page scroller is at the very top, and not on
 * something that scrolls itself (kanban columns) or opted out with
 * `data-no-ptr` (signature pads, maps, sliders).
 */
export function canStartPull(target: EventTarget | null, scroller: HTMLElement): boolean {
  if (scroller.scrollTop > 0) return false;
  let el = target instanceof Element ? target : null;
  while (el && el !== scroller) {
    if (el.hasAttribute("data-no-ptr") || scrollsVertically(el)) return false;
    el = el.parentElement;
  }
  return el === scroller;
}
