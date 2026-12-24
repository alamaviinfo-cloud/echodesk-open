/** Scroll and fade helpers of `UiTabs`' strip (they scroll the strip, never the page). */

/** Today's reveal: keeps the tab clear of the edge fades, measured from the strip's left (left-to-right only). */
export function revealTabLtr(box: HTMLElement, el: HTMLElement, margin = 24) {
  const left = el.offsetLeft - margin;
  const right = el.offsetLeft + el.offsetWidth + margin;
  if (left < box.scrollLeft) box.scrollLeft = Math.max(0, left);
  else if (right > box.scrollLeft + box.clientWidth) box.scrollLeft = right - box.clientWidth;
}

/** The glass design's reveal: measured on screen, so it also holds right to left (where `scrollLeft` runs negative). */
export function revealTab(box: HTMLElement, el: HTMLElement, margin = 24) {
  const strip = box.getBoundingClientRect();
  const tab = el.getBoundingClientRect();
  if (tab.left - margin < strip.left) box.scrollLeft -= strip.left - (tab.left - margin);
  else if (tab.right + margin > strip.right) box.scrollLeft += tab.right + margin - strip.right;
}

/** Which ends of the strip hide tabs; `start`/`end` follow the reading direction when `rtl`. */
export function stripOverflow(el: HTMLElement, rtl = false): { start: boolean; end: boolean } {
  const max = el.scrollWidth - el.clientWidth;
  const scrolled = rtl ? Math.abs(el.scrollLeft) : el.scrollLeft;
  return { start: scrolled > 1, end: max > 1 && scrolled < max - 1 };
}

/** The mask that fades only the ends that hide tabs. */
export function fadeMask(start: boolean, end: boolean, rtl = false): Record<string, string> | undefined {
  if (!start && !end) return undefined;
  const from = start ? "transparent 0, #000 16px" : "#000 0";
  const to = end ? "#000 calc(100% - 24px), transparent 100%" : "#000 100%";
  const mask = `linear-gradient(to ${rtl ? "left" : "right"}, ${from}, ${to})`;
  return { maskImage: mask, WebkitMaskImage: mask };
}

/** Roving focus of a tab strip: arrows step (wrapping), Home/End jump to the ends; -1 for any other key. */
export function rovingIndex(key: string, index: number, count: number): number {
  if (key === "ArrowRight") return (index + 1) % count;
  if (key === "ArrowLeft") return (index - 1 + count) % count;
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  return -1;
}
