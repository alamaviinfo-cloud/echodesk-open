import { computed, getCurrentScope, onMounted, onScopeDispose, ref, unref, watch, type ComponentPublicInstance, type Ref } from "vue";
import { CAM_FIGURE_FEW, CAM_FIGURE_MAX, CAM_FIGURE_MIN, camFigureAt, camFigureBeat, camFigureDuration, camFigureSteps, camPageHidden } from "~/utils/camFigure";
import { camPlay, camReducedMotion } from "~/utils/camMotion";

type Root = Ref<Element | ComponentPublicInstance | null | undefined>;

function elementOf(root: Root): Element | null {
  const value = unref(root);
  if (!value) return null;
  return value instanceof Element ? value : ((value as ComponentPublicInstance).$el as Element | null);
}

export interface CamFiguresOptions {
  /** The longest a move takes: the first count, or a change of half the figure or more. */
  duration?: number;
  /** `false`: no count from 0 when first seen (a tab's count); a change still rolls. */
  countIn?: boolean;
}

const IN_VIEW = 0.4;
const WAIT = 300;
const differ = (a: number[], b: number[]) => a.length !== b.length || a.some((value, i) => value !== b[i]);

/**
 * Figures that count: the first time `root` comes into view its numbers count up from 0,
 * and after that a change rolls from the shown numbers to the new ones, up or down (a save moving "This month"). Calm
 * (`utils/camFigure.ts`): the time follows the size of the change (240–700 ms), a change of a few
 * steps (12 → 13) only settles in, a figure moves in its own precision and never past its two ends, and everything
 * that changes in one frame shares one clock. While `moving` the caller shows `shown`; at rest it shows its exact
 * text, which is also what assistive technology should get. Nothing moves without IntersectionObserver or animation
 * frames, before the figures were seen, while they are out of view or the tab is hidden; under reduced motion the new
 * value is there at once (a 120 ms fade). Figures that will count in stay unseen until the observer's first answer.
 * Server render, tests and hidden tiles always carry the exact value.
 */
export function useCamFigures(root: Root, targets: () => number[], options: number | CamFiguresOptions = {}) {
  const given: CamFiguresOptions = typeof options === "number" ? { duration: options } : options;
  const { duration = CAM_FIGURE_MAX, countIn = true } = given;
  const seen = ref(false);
  const shown = ref<number[]>([]);
  // null: no element (a tile showing its skeleton), or one whose observer has not answered yet.
  let visible: boolean | null = null;
  let frame = 0;
  let observer: IntersectionObserver | null = null;

  function stop() {
    if (frame && typeof cancelAnimationFrame === "function") cancelAnimationFrame(frame);
    frame = 0;
  }

  /** The new value is already there: it arrives from the side it came from (reduced motion: a 120 ms fade). */
  function settle(rising: boolean) {
    const from = { opacity: 0.4, transform: `translateY(${rising ? 0.2 : -0.2}em)` };
    camPlay(elementOf(root), [from, { opacity: 1, transform: "translateY(0)" }], { duration: CAM_FIGURE_MIN, easing: "--ease-out" }, [{ opacity: 0.4 }, { opacity: 1 }]);
  }

  function run(to: number[], from: number[]) {
    stop();
    const steps = Math.max(0, ...to.map((value, i) => camFigureSteps(from[i] ?? 0, value)));
    const unseen = visible !== true || camPageHidden() || typeof requestAnimationFrame !== "function";
    if (unseen || steps <= CAM_FIGURE_FEW || camReducedMotion()) {
      shown.value = to;
      const changed = to.findIndex((value, i) => value !== (from[i] ?? 0));
      if (!unseen && changed >= 0) settle(to[changed]! > (from[changed] ?? 0));
      return;
    }
    const beat = camFigureBeat(camFigureDuration(from, to, duration));
    const tick = (now: number) => {
      const progress = Math.min(1, Math.max(0, (now - beat.start) / beat.duration));
      const eased = 1 - (1 - progress) ** 3;
      shown.value = progress < 1 ? to.map((value, i) => camFigureAt(from[i] ?? 0, value, eased)) : to;
      frame = progress < 1 ? requestAnimationFrame(tick) : 0;
    };
    shown.value = from;
    frame = requestAnimationFrame(tick);
  }

  const startOf = (to: number[]) => (shown.value.length === to.length ? shown.value : to.map(() => 0));

  // The observer answers a frame after the figures are first drawn. Until then figures that will count in are not
  // shown, or that frame would flash the real value before the count from 0. `WAIT` is the limit: never stuck unseen.
  let waiting: { el: HTMLElement; timer: ReturnType<typeof setTimeout> } | null = null;
  function reveal() {
    if (!waiting) return;
    clearTimeout(waiting.timer);
    waiting.el.style.opacity = "";
    waiting = null;
  }
  function hold(el: Element) {
    if (seen.value || !countIn || camReducedMotion() || !(el instanceof HTMLElement) || el.style.opacity) return;
    el.style.opacity = "0";
    waiting = { el, timer: setTimeout(reveal, WAIT) };
  }

  function onView(entries: IntersectionObserverEntry[]) {
    const entry = entries[entries.length - 1];
    if (!entry) return;
    reveal();
    const was = visible;
    visible = entry.isIntersecting && (entry.intersectionRatio === undefined || entry.intersectionRatio >= IN_VIEW - 0.01);
    const to = targets();
    if (!visible) {
      // Scrolled away mid-count, or changed where it cannot be seen: the exact value, at once.
      stop();
      if (seen.value) shown.value = to;
    } else if (!seen.value) {
      seen.value = true;
      if (countIn && !camReducedMotion()) run(to, to.map(() => 0));
      else shown.value = to;
    } else if (was === null && differ(shown.value, to)) {
      run(to, startOf(to));
    }
  }

  // The element may come later (a tile that first shows its skeleton), so the observer follows the ref.
  const mounted = ref(false);
  onMounted(() => (mounted.value = true));
  watch([mounted, () => elementOf(root)], ([isMounted, el]) => {
    observer?.disconnect();
    observer = null;
    visible = null;
    reveal();
    if (!isMounted || !el || typeof IntersectionObserver !== "function") return;
    observer = new IntersectionObserver(onView, { threshold: IN_VIEW });
    observer.observe(el);
    hold(el);
  }, { flush: "post" });

  watch(targets, (next) => {
    // `visible` null: the number changed behind a skeleton; the observer of the element that comes back rolls it.
    if (!seen.value || visible === null) return;
    if (differ(shown.value, next)) run(next, startOf(next));
  }, { deep: true });

  if (getCurrentScope()) onScopeDispose(() => {
    stop();
    reveal();
    observer?.disconnect();
  });

  const moving = computed(() => seen.value && differ(shown.value, targets()));
  return { shown, moving, seen };
}
