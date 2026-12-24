import { onBeforeUnmount, watch, type Ref } from "vue";
import { useCamUi } from "~/composables/useCamUi";
import { applyThemeColor } from "~/utils/theme";

/**
 * The light field behind a public page. Classes only, so the page is never
 * remounted when the look switches after hydration. The organization's colour (the readable scale of
 * `applyThemeColor`) lights the field while the glass design is on; with the glass design off
 * nothing is written to the element, and it is cleared again when the page goes.
 */
export function useCamPublicField(root: Ref<HTMLElement | null>, color: () => string | undefined | null) {
  const cam = useCamUi();
  watch(
    [root, cam, color],
    ([el, on, hex], previous) => {
      const before = previous?.[0];
      if (before && before !== el) applyThemeColor(before, "");
      if (!el) return;
      if (on && hex) applyThemeColor(el, hex);
      else if (previous?.[1]) applyThemeColor(el, "");
    },
    { immediate: true },
  );
  onBeforeUnmount(() => {
    if (root.value && cam.value) applyThemeColor(root.value, "");
  });
  return cam;
}
