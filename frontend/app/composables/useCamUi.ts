import { computed, onMounted, shallowRef, type Ref } from "vue";
import { useCamLayer } from "~/composables/useCamLayer";

// Becomes true once the first primitive has mounted: from then on nothing is hydrated any more.
const hydrated = shallowRef(false);

/**
 * Whether the appearance-only primitives (`UiButton`, `UiInput`, `UiCard`, …) draw their glass look. It follows `html.cam` like `useCamLayer`, but a primitive that is hydrated from server markup waits for
 * its mount: the server never knows `html.cam`, and hydration keeps the server's classes, so choosing the glass class
 * during hydration would leave the old one in the page. Primitives created later (client navigation, `ClientOnly`)
 * read the class directly. With the glass design off this is always false and the primitives render exactly as before.
 */
export function useCamUi(): Readonly<Ref<boolean>> {
  const layer = useCamLayer();
  if (hydrated.value) return layer;
  const mounted = shallowRef(false);
  onMounted(() => {
    mounted.value = true;
    hydrated.value = true;
  });
  return computed(() => mounted.value && layer.value);
}
