import type { Ref } from "vue";
import type { Distribution } from "~/types";
import { noteLinkSeen } from "~/utils/privateFiles";

/**
 * One beneficiary's distributions for the person's page tab: `GET …/distributions?beneficiary_id=`
 * with the aid-type filter, and the delete. The error stays on screen with a retry; rows already shown stay.
 */
export function useBeneficiaryDistributions(charityId: Ref<string>, beneficiaryId: Ref<string>) {
  const api = useApi();
  const toast = useToast();

  const rows = ref<Distribution[]>([]);
  /** The server's count: more than one page shows "n of m" under the list rather than cutting it silently. */
  const total = ref(0);
  const loading = ref(true);
  const error = ref<string | null>(null);
  const aidFilter = ref("");
  const base = computed(() => `/charities/${charityId.value}`);

  async function refresh() {
    loading.value = true;
    try {
      const params = new URLSearchParams({ beneficiary_id: beneficiaryId.value });
      if (aidFilter.value) params.set("aid_type", aidFilter.value);
      const res = await api.get<{ count: number; results: Distribution[] }>(`${base.value}/distributions?${params}`);
      rows.value = res.results;
      total.value = res.count;
      // Signature links are per viewer and end after 15–30 minutes: note when each arrived (memory only).
      for (const row of res.results) if (row.signature_url) noteLinkSeen(row.signature_url);
      error.value = null;
    } catch (e) {
      error.value = api.resolveError(e);
    } finally {
      loading.value = false;
    }
  }

  /** A fresh signature link for one distribution: the list is read again (the old link may have expired). */
  async function freshRow(id: string): Promise<Distribution | null> {
    await refresh();
    return rows.value.find((row) => row.id === id) ?? null;
  }

  async function remove(id: string): Promise<boolean> {
    try {
      await api.delete(`${base.value}/distributions/${id}`);
      await refresh();
      return true;
    } catch (e) {
      toast.error(api.resolveError(e));
      return false;
    }
  }

  watch([charityId, beneficiaryId, aidFilter], refresh, { immediate: true });

  return { rows, total, loading, error, aidFilter, refresh, freshRow, remove };
}
