import { computed, ref, toValue, watch, type MaybeRefOrGetter, type WritableComputedRef } from "vue";
import type { TabItem } from "~/components/ui/Tabs.vue";
import { useRouteTab } from "~/composables/useRouteTab";

/**
 * The tabs of a detail page (`DetailShell`): the main tabs keep their order and `?tab=` values; a
 * section picked from "More" is appended to their right, in the order it was picked. A link straight to such a
 * section shows it appended too. The active tab lives in the URL (`useRouteTab`); the first main tab is the default.
 * `inPlace`: a picked section is never appended — the row keeps its width and "More" names
 * the open section instead (`DetailShellTabs`), so a long row does not overflow and cut off the first tab.
 */
export function useDetailTabs(main: MaybeRefOrGetter<TabItem[]>, more: MaybeRefOrGetter<TabItem[]> = [], param = "tab", inPlace = false) {
  const allKeys = computed(() => [...toValue(main), ...toValue(more)].map((tab) => tab.key));
  // The default follows the main tabs, which may only arrive with the record: the URL keeps "" for it.
  const first = () => toValue(main)[0]?.key ?? "";
  const raw = useRouteTab<string>(param, "", allKeys);
  const tab: WritableComputedRef<string> = computed({
    get: () => raw.value || first(),
    set: (key) => (raw.value = key === first() ? "" : key),
  });
  const revealed = ref<string[]>([]);

  const isMore = (key: string) => toValue(more).some((item) => item.key === key);
  watch(tab, (key) => {
    if (inPlace) return;
    if (isMore(key) && !revealed.value.includes(key)) revealed.value = [...revealed.value, key];
  }, { immediate: true });

  const visible = computed<TabItem[]>(() => [
    ...toValue(main),
    ...revealed.value.map((key) => toValue(more).find((item) => item.key === key)).filter((item): item is TabItem => !!item),
  ]);
  const hidden = computed(() => toValue(more).filter((item) => !revealed.value.includes(item.key)));

  /** "More" → a section: shown to the right of the main tabs and opened. */
  function choose(key: string) {
    if (!isMore(key)) return;
    if (!inPlace && !revealed.value.includes(key)) revealed.value = [...revealed.value, key];
    tab.value = key;
  }

  return { tab, visible, hidden, choose };
}
