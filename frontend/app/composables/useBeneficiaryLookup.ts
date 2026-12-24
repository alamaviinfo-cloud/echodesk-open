import { onBeforeUnmount, ref, watch, type Ref } from "vue";
import type { BeneficiaryLookupItem, BeneficiaryLookupPage } from "~/types/quick";

/**
 * Debounced field search over the beneficiary registry (`/beneficiaries/lookup`):
 * name, code or household code — plus phone/ID for people who may see them.
 * An empty query lists the newest registrations. Only the newest answer is kept.
 */
export function useBeneficiaryLookup(query: Ref<string>, options: { limit?: number; debounceMs?: number } = {}) {
  const api = useApi();
  const charity = useCharity();
  const limit = options.limit ?? 10;
  const results = ref<BeneficiaryLookupItem[]>([]);
  const count = ref(0);
  const loading = ref(false);
  const failed = ref(false);
  /** A first answer arrived (skeleton only before it). */
  const loaded = ref(false);
  let seq = 0;
  let timer: ReturnType<typeof setTimeout> | null = null;

  async function search(): Promise<void> {
    const charityId = charity.current.value?.id;
    if (!charityId) return;
    const mine = ++seq;
    loading.value = true;
    failed.value = false;
    const params = new URLSearchParams({ limit: String(limit) });
    const q = query.value.trim();
    if (q) params.set("q", q);
    try {
      const page = await api.get<BeneficiaryLookupPage>(`/charities/${charityId}/beneficiaries/lookup?${params}`);
      if (mine !== seq) return;
      results.value = page.results;
      count.value = page.count;
      loaded.value = true;
    } catch {
      if (mine === seq) failed.value = true;
    } finally {
      if (mine === seq) loading.value = false;
    }
  }

  watch(query, () => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => void search(), options.debounceMs ?? 300);
  });
  onBeforeUnmount(() => {
    if (timer) clearTimeout(timer);
  });

  return { results, count, loading, failed, loaded, search };
}
