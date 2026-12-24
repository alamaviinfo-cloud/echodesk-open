import { scrollsVertically } from "~/utils/pullToRefresh";

/**
 * Swipe-down-to-close for bottom sheets (UiActionSheet, UiModal on phones), kept
 * free of DOM events so it can be tested. `useSheetDrag` wires it to touch events.
 */

/** Dragging this far down (or a third of a short sheet) closes it on release. */
export const SHEET_CLOSE_DISTANCE = 96;
/** A quick flick (px/ms) closes it even when it travelled less. */
export const SHEET_CLOSE_VELOCITY = 0.5;

export function shouldDismissSheet(dy: number, elapsedMs: number, sheetHeight: number): boolean {
  if (dy <= 0) return false;
  const distance = Math.min(SHEET_CLOSE_DISTANCE, sheetHeight / 3);
  const velocity = dy / Math.max(elapsedMs, 1);
  return dy >= distance || (dy >= 24 && velocity >= SHEET_CLOSE_VELOCITY);
}

/** The glass design's bottom sheet: a drag past 35 % of its height, or released faster than 0.6 px/ms, closes it. */
export const CAM_SHEET_CLOSE_RATIO = 0.35;
export const CAM_SHEET_CLOSE_VELOCITY = 0.6;

export function shouldDismissCamSheet(dy: number, elapsedMs: number, sheetHeight: number): boolean {
  if (dy <= 0) return false;
  return dy > sheetHeight * CAM_SHEET_CLOSE_RATIO || dy / Math.max(elapsedMs, 1) > CAM_SHEET_CLOSE_VELOCITY;
}

/**
 * A drag may move the sheet unless it starts in a field (text selection), in
 * something marked `data-no-drag`, or in a scroll box that is not at its top
 * (then the finger scrolls the content back up first).
 */
export function canDragSheet(target: EventTarget | null, panel: HTMLElement): boolean {
  let el = target instanceof Element ? target : null;
  while (el && el !== panel) {
    if (el.hasAttribute("data-no-drag") || el.matches("input, textarea, select, [contenteditable='true']")) return false;
    if (scrollsVertically(el) && el.scrollTop > 0) return false;
    el = el.parentElement;
  }
  return el === panel;
}
