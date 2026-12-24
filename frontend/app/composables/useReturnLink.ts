import { computed, onMounted, ref, type ComputedRef } from "vue";
import { pageLabelKeyOf, previousPage, returnLink, type PageBack } from "~/utils/pageBack";

/**
 * A page's back link (`PageHeader :back-to`): the page the person came from, named after it, else
 * `fallback`. Read after mount (the server has no history), so the first render matches the server's.
 * `onlyFrom`: see `returnLink`.
 */
export function useReturnLink(fallback: () => PageBack | null, onlyFrom?: string): ComputedRef<PageBack | null> {
  const { t } = useI18n();
  const route = useRoute();
  const previous = ref<string | null>(null);
  onMounted(() => (previous.value = previousPage(window.history.state, route.path)));
  const name = (to: string) => {
    const key = pageLabelKeyOf(to);
    return key ? t(key) : undefined;
  };
  return computed(() => returnLink(previous.value, fallback(), name, onlyFrom));
}
