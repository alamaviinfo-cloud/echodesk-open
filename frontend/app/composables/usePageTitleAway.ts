import { onBeforeUnmount, onMounted, ref, watch, type Ref } from "vue";

/**
 * The glass design's large title: true once the page header's title has scrolled
 * out under the top bar, which then says the title itself (the look and the motion are CSS: `.cam-page-header--away`
 * and `.cam-crumbs`). Only for the header that opens the sheet (`active` = `usePageHeaderOnField`); the sheet is the
 * scroller, so the title is "away" when it has left the sheet's top edge. Without IntersectionObserver the title in
 * the bar stays as it was.
 */
export function usePageTitleAway(title: Ref<HTMLElement | null>, active: Ref<boolean>) {
  const away = ref(false);
  let observer: IntersectionObserver | null = null;

  function stop() {
    observer?.disconnect();
    observer = null;
    away.value = false;
  }
  function start() {
    stop();
    const el = title.value;
    const sheet = el?.closest<HTMLElement>("main#main-content.cam-sheet");
    if (!el || !sheet || typeof IntersectionObserver === "undefined") return;
    observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[entries.length - 1];
        if (!entry) return;
        // Left by the top edge, not waiting below the fold.
        away.value = !entry.isIntersecting && entry.boundingClientRect.bottom <= (entry.rootBounds?.top ?? 0);
      },
      { root: sheet, threshold: 0 },
    );
    observer.observe(el);
  }

  watch(active, (on) => (on ? start() : stop()), { flush: "post" });
  onMounted(() => {
    if (active.value) start();
  });
  onBeforeUnmount(stop);

  return away;
}
