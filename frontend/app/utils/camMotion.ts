import { camFigureBeat, camFigureDuration, camPageHidden } from "~/utils/camFigure";
import { isClient } from "~/utils/env";

/**
 * Glass motion core. Zero-dependency: the Web Animations API plays "from" frames
 * on top of the finished DOM (no `fill`), so nothing ever depends on an animation having run, and an element that is
 * removed mid-motion simply stops. Only transform and opacity move (compositor-friendly). Reduced motion: nothing
 * travels; callers pass a short fade (120 ms) or nothing.
 */

export type CamFrames = Keyframe[];
export interface CamPlayOptions {
  duration?: number;
  /** A CSS easing, or a glass variable such as `--cam-ease-spring` (read from the root at play time). */
  easing?: string;
  delay?: number;
}

export function camReducedMotion(): boolean {
  return isClient && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function rootVar(name: string): string {
  if (!isClient) return "";
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** A glass easing variable, or the given CSS easing; `ease-out` when the variable is not set (the glass design off, tests). */
export function camEasing(easing: string | undefined): string {
  if (!easing) return "cubic-bezier(0.2, 0.7, 0.2, 1)";
  if (!easing.startsWith("--")) return easing;
  return rootVar(easing) || "cubic-bezier(0.2, 0.7, 0.2, 1)";
}

/**
 * Plays `frames` on `el`. Under reduced motion it plays `reducedFrames` as a 120 ms linear fade, or nothing.
 * Returns the animation (or null) and never throws: motion is decoration.
 */
export function camPlay(el: Element | null | undefined, frames: CamFrames, options: CamPlayOptions = {}, reducedFrames?: CamFrames): Animation | null {
  if (!el || typeof (el as HTMLElement).animate !== "function") return null;
  let keyframes = frames;
  let timing: KeyframeAnimationOptions = { duration: options.duration ?? 220, easing: camEasing(options.easing), delay: options.delay ?? 0 };
  if (camReducedMotion()) {
    if (!reducedFrames) return null;
    keyframes = reducedFrames;
    timing = { duration: 120, easing: "linear" };
  }
  try {
    const animation = (el as HTMLElement).animate(keyframes, timing);
    animation.finished?.catch(() => {});
    return animation;
  } catch {
    return null;
  }
}

const FADE_IN: CamFrames = [{ opacity: 0 }, { opacity: 1 }];

/** A tab's content arriving: 150 ms fade and 6 px from the side it came from (`dir` −1 / 0 / 1). */
export function camSwapIn(el: Element | null | undefined, dir: number) {
  const x = dir === 0 ? 0 : dir * 6;
  const from = x ? `translateX(${x}px)` : "translateY(6px)";
  return camPlay(el, [{ opacity: 0, transform: from }, { opacity: 1, transform: "none" }], { duration: 180, easing: "--ease-out" }, FADE_IN);
}

/** A new row or card lands: from 8 px above, slightly small, on the firm spring; reduced: a fade. */
export function camLand(el: Element | null | undefined, delay = 0) {
  return camPlay(
    el,
    [{ opacity: 0, transform: "translateY(-8px) scale(.98)" }, { opacity: 1, transform: "none" }],
    { duration: 420, easing: "--cam-ease-spring-firm", delay },
    FADE_IN,
  );
}

/**
 * The success echo (the product's signature): a soft wash over the element and one ring that leaves it
 * and fades. Both live in one temporary layer on `document.body` (pointer-events none), so the element's own layout,
 * overflow and background are never touched. Reduced motion: the wash only, held about a second, no ring.
 */
export function camEcho(el: Element | null | undefined, tone: "done" | "brand" = "done") {
  if (!isClient || !el || !(el instanceof HTMLElement) || typeof el.animate !== "function") return;
  const rect = el.getBoundingClientRect();
  if (rect.width < 2 || rect.height < 2) return;
  const reduced = camReducedMotion();
  const layer = document.createElement("span");
  layer.className = "cam-echo";
  layer.dataset.tone = tone;
  layer.setAttribute("aria-hidden", "true");
  const radius = getComputedStyle(el).borderRadius;
  Object.assign(layer.style, {
    left: `${rect.left + window.scrollX}px`,
    top: `${rect.top + window.scrollY}px`,
    width: `${rect.width}px`,
    height: `${rect.height}px`,
    borderRadius: !radius || radius === "0px" ? "10px" : radius,
  });
  const ring = document.createElement("span");
  ring.className = "cam-echo-ring";
  if (!reduced) layer.appendChild(ring);
  document.body.appendChild(layer);
  const remove = () => layer.remove();
  const wash = layer.animate(
    reduced ? [{ opacity: 1 }, { opacity: 1, offset: 0.85 }, { opacity: 0 }] : [{ opacity: 1 }, { opacity: 0 }],
    { duration: reduced ? 1000 : 900, easing: reduced ? "linear" : "cubic-bezier(0.2, 0.7, 0.2, 1)" },
  );
  if (!reduced) {
    // The ring grows ~8 px past each edge, whatever the element's size.
    const sx = 1 + 16 / rect.width;
    const sy = 1 + 16 / rect.height;
    ring.animate([{ opacity: 0.85, transform: "scale(1)" }, { opacity: 0, transform: `scale(${sx.toFixed(4)}, ${sy.toFixed(4)})` }], {
      duration: 900,
      easing: "cubic-bezier(0.2, 0.7, 0.2, 1)",
    });
  }
  wash.finished.then(remove, remove);
  camFieldEcho();
}

let fieldEcho: Animation | null = null;

/**
 * The success echo reaching the light field: one ring leaves the brand
 * mark once (`CamFieldRings` in the shell, 2.2 s ease-out, transform and opacity). Every `camEcho` sends it. Never a
 * second ring while one is on its way, nothing under reduced motion or where the shell has no field ring.
 */
export function camFieldEcho() {
  if (!isClient || fieldEcho || camReducedMotion()) return;
  const ring = document.querySelector<HTMLElement>(".cam-field-echo");
  if (!ring || typeof ring.animate !== "function") return;
  let run: Animation;
  try {
    run = ring.animate([{ opacity: 0.7, transform: "scale(1)" }, { opacity: 0, transform: "scale(12)" }], { duration: 2200, easing: camEasing("--ease-out") });
  } catch {
    return;
  }
  fieldEcho = run;
  const clear = () => {
    if (fieldEcho === run) fieldEcho = null;
  };
  if (run.finished) run.finished.then(clear, clear);
  else clear();
}

/* ---------- Shared-element glide (the rail's drop, the tab bar's pill) ---------- */

const glideLast = new Map<string, { rect: DOMRect; at: number }>();

function visible(rect: DOMRect) {
  return rect.width > 2 && rect.height > 2;
}

/** The leaving marker remembers where it stood (call before it is removed). */
export function camGlideLeave(group: string, el: Element | null | undefined) {
  if (!el) return;
  const rect = el.getBoundingClientRect();
  if (visible(rect)) glideLast.set(group, { rect, at: Date.now() });
}

/**
 * The arriving marker travels from where the last one of its group stood (FLIP, on the spring), if that was a moment
 * ago; otherwise it simply appears. Reduced motion: a 120 ms fade in place.
 */
export function camGlideEnter(group: string, el: Element | null | undefined, easing = "--cam-ease-spring") {
  if (!el) return null;
  const last = glideLast.get(group);
  glideLast.delete(group);
  if (!last || Date.now() - last.at > 700) return null;
  const rect = el.getBoundingClientRect();
  if (!visible(rect)) return null;
  const dx = last.rect.left - rect.left;
  const dy = last.rect.top - rect.top;
  if (Math.abs(dx) + Math.abs(dy) < 1) return null;
  const sx = last.rect.width / rect.width;
  const sy = last.rect.height / rect.height;
  return camPlay(
    el,
    [
      { transformOrigin: "0 0", transform: `translate(${dx}px, ${dy}px) scale(${sx}, ${sy})` },
      { transformOrigin: "0 0", transform: "none" },
    ],
    { duration: 420, easing },
    FADE_IN,
  );
}

/** Test hook. */
export function camGlideReset() {
  glideLast.clear();
}

/* ---------- Bars that draw once ---------- */

/* ---------- List moves ---------- */

/** Above this many rows a list changes at once: FLIP on that many costs more than it tells. */
export const CAM_FLIP_MAX = 50;

export interface CamFlipSnapshot {
  origin: DOMRect;
  rects: Map<Element, DOMRect>;
}

const flipRunning = new WeakMap<Element, Animation>();

function camOn(): boolean {
  return isClient && document.documentElement.classList.contains("cam");
}

/** Up to this many rows leaving or arriving are told one by one (a ghost fades out, a new row lands); more is a filter. */
export const CAM_FLIP_FEW = 3;

const GHOST = "data-cam-ghost";
const GHOST_STRIP = ["id", "name", "for", "data-echo-id", "data-testid", "data-panel-current"];

function flipItems(container: Element, selector?: string): Element[] {
  const items = selector ? Array.from(container.querySelectorAll(selector)) : Array.from(container.children);
  // A ghost is not a row: counted, it would slide or leave a ghost of its own on the next change.
  return items.filter((item) => !item.closest(`[${GHOST}]`));
}

/** Before a list changes: where each row or card stands, relative to the list (null: the glass design off, empty or too long). */
export function camFlipCapture(container: Element | null | undefined, selector?: string): CamFlipSnapshot | null {
  if (!container || !camOn()) return null;
  const items = flipItems(container, selector);
  if (!items.length || items.length > CAM_FLIP_MAX) return null;
  const rects = new Map<Element, DOMRect>();
  for (const item of items) rects.set(item, item.getBoundingClientRect());
  return { origin: container.getBoundingClientRect(), rects };
}

/**
 * A row that left: its copy stands where the row stood (over the list, out of the flow, never reachable by pointer,
 * keyboard or assistive technology) and fades out in 180 ms while the others close the gap. No ghost for a table row
 * (a `tr` cannot be placed), for a row already folded away (`camFoldOut`), under reduced motion or without `animate`.
 */
function flipGhost(container: HTMLElement, gone: Element, was: DOMRect, before: DOMRect, origin: DOMRect) {
  if (!(gone instanceof HTMLElement) || gone instanceof HTMLTableRowElement || gone instanceof HTMLTableCellElement) return;
  if (!visible(was) || typeof gone.animate !== "function") return;
  const ghost = gone.cloneNode(true) as HTMLElement;
  for (const el of [ghost, ...Array.from(ghost.querySelectorAll("*"))]) for (const name of GHOST_STRIP) el.removeAttribute(name);
  ghost.setAttribute(GHOST, "");
  ghost.setAttribute("aria-hidden", "true");
  ghost.setAttribute("inert", "");
  Object.assign(ghost.style, {
    position: "absolute",
    left: "0px",
    top: "0px",
    width: `${was.width}px`,
    height: `${was.height}px`,
    margin: "0",
    boxSizing: "border-box",
    listStyle: "none",
    pointerEvents: "none",
  });
  container.appendChild(ghost);
  // Placed by measuring where "0, 0" put it: right whatever the list's positioned ancestor, borders and scroll are.
  const at = ghost.getBoundingClientRect();
  ghost.style.left = `${origin.left + (was.left - before.left) - at.left}px`;
  ghost.style.top = `${origin.top + (was.top - before.top) - at.top}px`;
  const animation = camPlay(ghost, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "scale(.98)" }], { duration: 180, easing: "--ease-out" });
  // No `fill`: the inline style holds the last frame until the copy is removed.
  ghost.style.opacity = "0";
  const remove = () => ghost.remove();
  if (animation?.finished) animation.finished.then(remove, remove);
  else remove();
}

/**
 * After the change: rows that stayed slide from their old place on the firm spring (320 ms, no overshoot). A few rows
 * (`CAM_FLIP_FEW`) leaving or arriving are told: each one that left fades out where it stood (`flipGhost`), each new
 * one lands (`camLand`). More than that is a filter or a new page: no ghosts, new rows fade in (180 ms). Measured
 * against the list itself, so a list pushed down as a whole does not slide. Reduced motion: nothing slides, no
 * ghosts; new rows keep their 120 ms fade. Returns how many rows slid.
 */
export function camFlipPlay(container: Element | null | undefined, before: CamFlipSnapshot | null, selector?: string): number {
  if (!container || !before) return 0;
  const items = flipItems(container, selector);
  if (items.length > CAM_FLIP_MAX) return 0;
  // A row still sliding from the last change is measured at rest.
  for (const item of items) {
    flipRunning.get(item)?.cancel();
    flipRunning.delete(item);
  }
  const origin = container.getBoundingClientRect();
  const rects = new Map<Element, DOMRect>();
  for (const item of items) rects.set(item, item.getBoundingClientRect());
  const entered = items.filter((item) => !before.rects.has(item) && visible(rects.get(item)!));
  const left = Array.from(before.rects.keys()).filter((item) => !rects.has(item));
  let moved = 0;
  for (const item of items) {
    const now = rects.get(item)!;
    const was = before.rects.get(item);
    // A row that was hidden (a collapsed section opening) has no old place to come from.
    if (!visible(now) || !was || !visible(was)) continue;
    const dx = was.left - before.origin.left - (now.left - origin.left);
    const dy = was.top - before.origin.top - (now.top - origin.top);
    if (Math.abs(dx) + Math.abs(dy) < 1) continue;
    const animation = camPlay(item, [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { duration: 320, easing: "--cam-ease-spring-firm" });
    if (animation) {
      flipRunning.set(item, animation);
      moved++;
    }
  }
  for (const item of entered) {
    if (entered.length <= CAM_FLIP_FEW) camLand(item);
    else camPlay(item, FADE_IN, { duration: 180, easing: "--ease-out" }, FADE_IN);
  }
  if (left.length <= CAM_FLIP_FEW && !camReducedMotion() && container instanceof HTMLElement) {
    for (const item of left) flipGhost(container, item, before.rects.get(item)!, before.origin, origin);
  }
  return moved;
}
