/**
 * Calm counting: the pure parts behind `useCamFigures` and `vCamFill`. A
 * figure moves for as long as its change is big, in its own precision, never outside the two values it moves
 * between, and on one clock with whatever else changed in the same frame. Display only: no amount is recomputed, the
 * value at rest is always the caller's own text.
 */

export const CAM_FIGURE_MIN = 240;
export const CAM_FIGURE_MAX = 700;
/** A change of this many steps or fewer (12 → 13) does not count: the new value settles in. */
export const CAM_FIGURE_FEW = 3;
/** From this many whole units on a money figure counts in whole units, so its cents do not spin on the way. */
const WHOLE_FROM = 50;
/** Moves asked for within this many ms (one frame, with slack) are one group. */
const BEAT_WINDOW = 34;

const isWhole = (n: number) => Math.abs(n - Math.round(n)) < 1e-6;

/** Steps to one unit while moving: 1 for whole numbers and big changes, 10 or 100 for a figure with one or two decimals. */
export function camFigureScale(from: number, to: number): number {
  if (Math.abs(to - from) >= WHOLE_FROM) return 1;
  if (isWhole(from) && isWhole(to)) return 1;
  return isWhole(from * 10) && isWhole(to * 10) ? 10 : 100;
}

/** How many steps the move has (what `CAM_FIGURE_FEW` is measured in). */
export function camFigureSteps(from: number, to: number): number {
  return Math.round(Math.abs(to - from) * camFigureScale(from, to));
}

/** The figure at `eased` (0…1) of the way: in its own precision, never past either end, exactly `to` at 1. */
export function camFigureAt(from: number, to: number, eased: number): number {
  if (eased >= 1 || from === to) return to;
  const scale = camFigureScale(from, to);
  const value = Math.round((from + (to - from) * eased) * scale) / scale;
  return Math.min(Math.max(value, Math.min(from, to)), Math.max(from, to));
}

/**
 * How long a group's move takes: the biggest relative change sets it (half of the figure or more = `max`, a couple
 * of percent ≈ `CAM_FIGURE_MIN`), and a short count (3 → 9) is not stretched over the whole time.
 */
export function camFigureDuration(from: number[], to: number[], max = CAM_FIGURE_MAX): number {
  const min = Math.min(CAM_FIGURE_MIN, max);
  let share = 0;
  let steps = 0;
  to.forEach((value, i) => {
    const start = from[i] ?? 0;
    const size = Math.max(Math.abs(value), Math.abs(start));
    if (size > 0) share = Math.max(share, Math.abs(value - start) / size);
    steps = Math.max(steps, camFigureSteps(start, value));
  });
  return Math.round(Math.min(min + (max - min) * Math.min(1, share * 2), Math.max(min, steps * 40)));
}

export interface CamFigureBeat { start: number; duration: number }
let beat: CamFigureBeat | null = null;

/**
 * One clock for what changes together: every move asked for within a frame of the first shares its start and the
 * longest duration among them (a holder reads `duration` on each frame, so a later, longer move still carries it).
 */
export function camFigureBeat(duration: number, now: number = performance.now()): CamFigureBeat {
  if (beat && now >= beat.start && now - beat.start < BEAT_WINDOW) beat.duration = Math.max(beat.duration, duration);
  else beat = { start: now, duration };
  return beat;
}

/** Whether the page can be seen at all: nothing counts in a hidden tab. */
export function camPageHidden(): boolean {
  return typeof document !== "undefined" && document.visibilityState === "hidden";
}
