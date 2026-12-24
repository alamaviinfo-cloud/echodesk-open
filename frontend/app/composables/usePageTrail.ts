import { isRef, onUnmounted, ref, toRaw, watch, type Ref } from "vue";

export interface PageCrumb {
  label: string;
  /** Where the crumb leads; a crumb without one is plain text. */
  to?: string;
}

export const PAGE_TRAIL_STATE = "page:trail";

/**
 * The levels between the menu's entry and the page's own title in the top bar's trail, for a page nested under a
 * record ("Surveys › Winter needs › Responses"). Cleared when the page leaves, like `usePageTitle` (only what it wrote).
 */
export function usePageTrail(trail: PageCrumb[] | Ref<PageCrumb[]>) {
  const state = useState<PageCrumb[]>(PAGE_TRAIL_STATE, () => []);
  const source = isRef(trail) ? trail : ref(trail);

  let written: PageCrumb[] | null = null;
  watch(source, (crumbs) => {
    // Compared raw: the state hands back a reactive proxy of a plain array, never the array itself.
    written = toRaw(crumbs);
    state.value = crumbs;
  }, { immediate: true });

  onUnmounted(() => {
    if (toRaw(state.value) === written) state.value = [];
  });

  return state;
}
