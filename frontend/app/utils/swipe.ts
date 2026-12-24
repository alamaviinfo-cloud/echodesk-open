/**
 * Swipe-to-act maths for list rows (My tasks): which axis a drag follows, how
 * far the row moves under the finger, and whether letting go fires the action.
 * Pure, so the gesture is tested without touch events.
 */
export type SwipeDirection = "left" | "right";
export type SwipeAllowed = Record<SwipeDirection, boolean>;

/** Movement (px) before the drag commits to an axis — below it a tap stays a tap. */
export const SWIPE_SLOP = 10;
/** A fast flick (px/ms) fires with half the distance. */
const FLICK_VELOCITY = 0.6;
/** Past the threshold the row follows the finger at this rate (rubber band). */
const OVERDRAG = 0.35;
/** A direction with no action barely moves, so the row says "nothing here". */
const BLOCKED_PULL = 0.12;
const BLOCKED_MAX = 24;

/** Horizontal wins only when clearly sideways, so vertical scrolling never turns into a swipe. */
export function swipeAxis(dx: number, dy: number, slop = SWIPE_SLOP): "x" | "y" | null {
  if (Math.abs(dx) < slop && Math.abs(dy) < slop) return null;
  return Math.abs(dx) > Math.abs(dy) * 1.2 ? "x" : "y";
}

/** Distance that fires the action: a third of the row, 72–140 px. */
export function swipeThreshold(width: number): number {
  return Math.min(140, Math.max(72, width * 0.35));
}

export function directionOf(dx: number): SwipeDirection {
  return dx >= 0 ? "right" : "left";
}

/** Where the row is drawn for a finger offset `dx`. */
export function swipeOffset(dx: number, threshold: number, allowed: SwipeAllowed): number {
  const abs = Math.abs(dx);
  if (!allowed[directionOf(dx)]) return Math.sign(dx) * Math.min(BLOCKED_MAX, abs * BLOCKED_PULL);
  const eased = abs <= threshold ? abs : threshold + (abs - threshold) * OVERDRAG;
  return Math.sign(dx) * eased;
}

/** The action a release fires: far enough, or a quick flick the same way; else null (snap back). */
export function swipeResult(dx: number, threshold: number, velocity: number, allowed: SwipeAllowed): SwipeDirection | null {
  const direction = directionOf(dx);
  if (!dx || !allowed[direction]) return null;
  if (Math.abs(dx) >= threshold) return direction;
  const flick = Math.abs(velocity) >= FLICK_VELOCITY && Math.sign(velocity) === Math.sign(dx);
  return flick && Math.abs(dx) >= threshold / 2 ? direction : null;
}
