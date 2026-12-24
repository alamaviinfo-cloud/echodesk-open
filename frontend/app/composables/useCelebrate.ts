import { ref } from "vue";
import { isClient } from "~/utils/env";

interface Burst {
  id: number;
  x: number;
  y: number;
}

/** Where a burst starts: a click/key event, the element that was activated, or a point. */
export type CelebrateOrigin =
  | Event
  | Element
  | { clientX?: number; clientY?: number }
  | null
  | undefined;

const bursts = ref<Burst[]>([]);
let counter = 0;

function prefersReducedMotion(): boolean {
  return isClient && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function centerOf(el: Element): { x: number; y: number } {
  const rect = el.getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
}

function viewportCenter(): { x: number; y: number } {
  return { x: window.innerWidth / 2, y: window.innerHeight / 2 };
}

/**
 * Keyboard-activated clicks (Enter/Space) report clientX/Y = 0 and `detail` 0;
 * for those the burst starts at the activated element, not the top-left corner.
 */
export function originPoint(origin: CelebrateOrigin): { x: number; y: number } {
  if (!origin) return viewportCenter();
  if (typeof Element !== "undefined" && origin instanceof Element) return centerOf(origin);
  const pointer = origin as { clientX?: number; clientY?: number; detail?: number; target?: EventTarget | null };
  const fromKeyboard = pointer.detail === 0 || (!pointer.clientX && !pointer.clientY);
  if (!fromKeyboard && pointer.clientX !== undefined && pointer.clientY !== undefined) {
    return { x: pointer.clientX, y: pointer.clientY };
  }
  const target = pointer.target;
  if (typeof Element !== "undefined" && target instanceof Element) return centerOf(target);
  return viewportCenter();
}

/**
 * Lightweight one-shot confetti burst — used to make task completion feel
 * rewarding. Mount <FxConfetti/> once (in the layout). Nothing is created when
 * the user prefers reduced motion.
 */
export function useCelebrate() {
  function celebrate(x: number, y: number) {
    if (prefersReducedMotion()) return;
    const id = ++counter;
    bursts.value = [...bursts.value, { id, x, y }];
    setTimeout(() => {
      bursts.value = bursts.value.filter((b) => b.id !== id);
    }, 900);
  }

  function celebrateAt(origin?: CelebrateOrigin) {
    if (!isClient) return;
    const { x, y } = originPoint(origin);
    celebrate(x, y);
  }

  return { bursts, celebrate, celebrateAt };
}
