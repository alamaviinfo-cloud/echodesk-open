import type { StatusFamily } from "~/utils/status";

/**
 * The glass design's ring vocabulary: every status family
 * has its own shape, so a status reads without colour. The word always stands beside it; the shape is decoration
 * for sighted readers (aria-hidden). Drawn in a 16 × 16 box with `currentColor`.
 */
export interface RingPart {
  tag: "circle" | "path";
  attrs: Record<string, string | number>;
}

const RING = { cx: 8, cy: 8, r: 5, fill: "none", stroke: "currentColor", "stroke-width": 1.6 };

export const STATUS_RING: Record<StatusFamily, { shape: string; parts: RingPart[] }> = {
  // Not started: an empty ring.
  draft: { shape: "ring", parts: [{ tag: "circle", attrs: RING }] },
  // Someone has to act: a dashed ring.
  waiting: { shape: "dashed-ring", parts: [{ tag: "circle", attrs: { ...RING, "stroke-dasharray": "2.2 2.2" } }] },
  // Running: a ring a quarter full.
  active: { shape: "quarter-ring", parts: [{ tag: "circle", attrs: RING }, { tag: "path", attrs: { d: "M8 3a5 5 0 0 1 5 5H8Z", fill: "currentColor" } }] },
  // Finished well: a full drop.
  done: { shape: "filled", parts: [{ tag: "circle", attrs: { cx: 8, cy: 8, r: 5, fill: "currentColor" } }] },
  // Attention: a triangle.
  problem: { shape: "triangle", parts: [{ tag: "path", attrs: { d: "M8 2.5 13.5 12.5h-11Z", fill: "none", stroke: "currentColor", "stroke-width": 1.6, "stroke-linejoin": "round" } }] },
  // Over: a struck-through ring.
  closed: { shape: "struck-ring", parts: [{ tag: "circle", attrs: RING }, { tag: "path", attrs: { d: "M5.2 10.8 10.8 5.2", stroke: "currentColor", "stroke-width": 1.6 } }] },
  // Special emphasis: a ring around a dot.
  brand: { shape: "dotted-ring", parts: [{ tag: "circle", attrs: RING }, { tag: "circle", attrs: { cx: 8, cy: 8, r: 2, fill: "currentColor" } }] },
};

/** Each family's glass text colour hook, spelled out so the CSS build keeps every one (`assets/css/cam-ui-page.css`). */
export const STATUS_CAM_CLASS: Record<StatusFamily, string> = {
  draft: "cam-state--draft",
  waiting: "cam-state--waiting",
  active: "cam-state--active",
  done: "cam-state--done",
  problem: "cam-state--problem",
  closed: "cam-state--closed",
  brand: "cam-state--brand",
};
