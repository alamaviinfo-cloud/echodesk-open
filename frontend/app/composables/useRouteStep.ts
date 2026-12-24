import { computed, ref, watch, type ComputedRef, type Ref } from "vue";
import { useRouteTab } from "~/composables/useRouteTab";

export interface RouteStep {
  current: ComputedRef<number>;
  key: ComputedRef<string>;
  /** Furthest step index reached so far (a linear rail may only go back to it). */
  reached: Ref<number>;
  isFirst: ComputedRef<boolean>;
  isLast: ComputedRef<boolean>;
  go: (index: number) => void;
}

/**
 * The step of a multi-step flow kept in the URL query (`?step=address`, like `useRouteTab`): a refresh, a shared
 * link or the back button lands on the same step, and that step counts as reached. The first step is never written.
 * Whether the data of the earlier steps is there (a saved draft) is the page's to check, not the address's.
 * Outside a router it is local state.
 */
export function useRouteStep(
  keys: Ref<readonly string[]>,
  options: { param?: string; reached?: Ref<number | undefined> } = {},
): RouteStep {
  const visited = ref(0);
  const reached = computed({
    get: () => Math.max(options.reached?.value ?? 0, visited.value),
    set: (value: number) => (visited.value = value),
  });
  const fallback = computed(() => keys.value[0] ?? "");
  const tab = useRouteTab<string>(options.param ?? "step", fallback.value, keys);

  const current = computed(() => Math.max(0, keys.value.indexOf(tab.value)));
  watch(current, (index) => {
    if (index > visited.value) visited.value = index;
  }, { immediate: true });

  function go(index: number) {
    const key = keys.value[index];
    if (key === undefined) return;
    if (index > reached.value) reached.value = index;
    tab.value = key;
  }

  return {
    current,
    key: computed(() => keys.value[current.value] ?? ""),
    reached,
    isFirst: computed(() => current.value === 0),
    isLast: computed(() => current.value >= keys.value.length - 1),
    go,
  };
}
