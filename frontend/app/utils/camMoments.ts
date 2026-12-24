import { onScopeDispose, ref, type Ref } from "vue";
import { isClient } from "~/utils/env";
import { camPlay, camReducedMotion, type CamFrames } from "~/utils/camMotion";

/**
 * Glass moments: small answers to one action, played from
 * `camMotion.ts` over the finished DOM. Feedback starts at once (≤ 250 ms), nothing waits on an animation, and under
 * reduced motion nothing travels (a 120 ms fade or nothing). Their layers and CSS-only parts are in
 * `assets/css/cam-ui-moments.css`.
 */

const FADE_IN: CamFrames = [{ opacity: 0 }, { opacity: 1 }];

/** Whether the glass design is on (`html.cam`). */
export function camOn(): boolean {
  return isClient && document.documentElement.classList.contains("cam");
}

/**
 * `frames` held at their first frame for `lead` ms, then played over `duration`: a short offset without `delay`
 * (a delayed "from" frame would show the finished element first, then hide it).
 */
export function camLead(frames: CamFrames, lead: number, duration: number): { frames: CamFrames; duration: number } {
  if (lead <= 0 || frames.length < 2) return { frames, duration };
  const total = lead + duration;
  const first = frames[0]!;
  return { frames: [{ ...first, offset: 0 }, { ...first, offset: lead / total }, ...frames.slice(1)], duration: total };
}

/**
 * Draws an icon's strokes (paths, lines, polylines) from nothing in `duration` ms (`stroke-dashoffset`, from each
 * shape's own length). Nothing under reduced motion or where a shape cannot be measured. Returns how many drew.
 */
export function camDraw(root: Element | null | undefined, duration = 240): number {
  if (!root || camReducedMotion()) return 0;
  let drawn = 0;
  root.querySelectorAll("path, line, polyline").forEach((shape) => {
    const geometry = shape as SVGGeometryElement;
    if (typeof geometry.getTotalLength !== "function") return;
    let length = 0;
    try {
      length = geometry.getTotalLength();
    } catch {
      return;
    }
    if (!(length > 0)) return;
    const dash = `${length} ${length}`;
    const played = camPlay(shape, [{ strokeDasharray: dash, strokeDashoffset: `${length}` }, { strokeDasharray: dash, strokeDashoffset: "0" }], { duration, easing: "--ease-out" });
    if (played) drawn++;
  });
  return drawn;
}

/* ---------- Empty states ---------- */

const seenEmpty = new Set<string>();

/**
 * An empty state arriving. Default: the first time a given one (`key`) shows in this session, its icon scales in and
 * draws (320 ms, spring) and the words and actions follow 40 and 80 ms later; afterwards it simply stands. Filtered:
 * a 150 ms fade every time. The glass design only. Reduced motion: one 120 ms fade the first time, then nothing.
 * `quiet` (hydration of server markup) marks it seen without playing.
 */
export function camEmptyArrive(root: Element | null | undefined, options: { key: string; filtered?: boolean; quiet?: boolean }) {
  if (!root || !camOn()) return;
  if (options.filtered) {
    if (!options.quiet) camPlay(root, FADE_IN, { duration: 150, easing: "--ease-out" }, FADE_IN);
    return;
  }
  if (seenEmpty.has(options.key)) return;
  seenEmpty.add(options.key);
  if (options.quiet) return;
  if (camReducedMotion()) {
    camPlay(root, FADE_IN, {}, FADE_IN);
    return;
  }
  const icon = root.querySelector(".cam-empty-icon");
  camPlay(icon, [{ opacity: 0, transform: "scale(.82)" }, { opacity: 1, transform: "none" }], { duration: 320, easing: "--cam-ease-spring" });
  camDraw(icon, 320);
  for (const child of Array.from(root.children)) {
    if (child === icon) continue;
    const lead = camLead([{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], child.matches("p") ? 40 : 80, 200);
    camPlay(child, lead.frames, { duration: lead.duration, easing: "--ease-out" });
  }
}

/* ---------- Drag lift ---------- */

const LIFT_SHADOW = "0 14px 30px -10px rgb(10 30 30 / 0.35)";

/**
 * HTML5 drag start: the card is lifted (`data-cam-lift="up"`: 1.03 and a deeper shadow, not dimmed) while the browser
 * takes its drag picture, then a frame later becomes the dimmed place it left (`"away"`, 150 ms). An attribute, not a
 * class: Vue rewrites the card's `class` when its dragging state renders. The glass design only.
 */
export function camLiftStart(el: Element | null | undefined) {
  if (!(el instanceof HTMLElement) || !camOn()) return;
  el.dataset.camLift = "up";
  const settle = () => {
    if (el.dataset.camLift === "up") el.dataset.camLift = "away";
  };
  if (typeof requestAnimationFrame === "function") requestAnimationFrame(() => setTimeout(settle, 0));
  else setTimeout(settle, 0);
}

/** Drag end (dropped or cancelled): the card's lift goes. */
export function camLiftEnd(el: Element | null | undefined) {
  if (el instanceof HTMLElement) delete el.dataset.camLift;
}

/**
 * The dropped card settles into its new slot: from 1.03 and the lifted shadow to rest on `--cam-ease-spring`. It uses
 * the `scale` property, so a list's FLIP move (`transform`) still runs underneath. Reduced motion: nothing.
 */
export function camSettleDrop(el: Element | null | undefined): Animation | null {
  if (!(el instanceof HTMLElement) || !camOn()) return null;
  const rest = getComputedStyle(el).boxShadow;
  return camPlay(
    el,
    [
      { scale: "1.03", boxShadow: LIFT_SHADOW },
      { scale: "1", boxShadow: !rest || rest === "none" ? "0 0 0 0 transparent" : rest },
    ],
    { duration: 420, easing: "--cam-ease-spring" },
  );
}

/* ---------- The working glow: paused while off screen ---------- */

/* ---------- Save confirmation ---------- */

/**
 * The opt-in "Kaydedildi" of a save button: call `flash()` after a save the server accepted and pass `saved` to
 * `UiButton :saved`; the button shows a drawn ✓ and the word for `ms` (1.2 s), then its label again.
 */
export function useCamSaved(ms = 1200): { saved: Ref<boolean>; flash: () => void } {
  const saved = ref(false);
  let timer: ReturnType<typeof setTimeout> | null = null;
  function flash() {
    if (timer) clearTimeout(timer);
    saved.value = true;
    timer = setTimeout(() => {
      saved.value = false;
      timer = null;
    }, ms);
  }
  onScopeDispose(() => {
    if (timer) clearTimeout(timer);
  });
  return { saved, flash };
}

/** Test hook. */
export function camMomentsReset() {
  seenEmpty.clear();
}
