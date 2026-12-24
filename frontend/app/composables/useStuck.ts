import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

/**
 * True while a sticky strip is stuck (a record page's tab row): `sentinel` is a 1 px element right above the strip;
 * once it has left the scroller's top edge, the strip below it stands stuck. The scroller is the page's `<main>` (the
 * sheet) when there is one, else the viewport. Without IntersectionObserver it stays false.
 */
export function useStuck(sentinel: Ref<HTMLElement | null>) {
  const stuck = ref(false);
  let observer: IntersectionObserver | null = null;

  onMounted(() => {
    const el = sentinel.value;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const root = el.closest<HTMLElement>("main");
    observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[entries.length - 1];
        if (!entry) return;
        stuck.value = !entry.isIntersecting && entry.boundingClientRect.bottom <= (entry.rootBounds?.top ?? 0) + 1;
      },
      { root, threshold: 0 },
    );
    observer.observe(el);
  });
  onBeforeUnmount(() => observer?.disconnect());

  return stuck;
}
