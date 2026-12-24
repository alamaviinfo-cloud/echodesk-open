import { computed, ref, watch, type Ref } from "vue";
import type { BeneficiaryHousehold } from "~/types";
import type { FilterModel } from "~/utils/filterBar";

/** Today's page size of the households list (the backend caps it at 200). */
export const HOUSEHOLD_PAGE_SIZE = 48;
/** The statuses the old tab accepted from the URL; anything else is ignored (unfiltered list), as today. */
export const HOUSEHOLD_STATUSES = ["registered", "verified", "served", "inactive"] as const;

const single = (value: FilterModel[string] | undefined) => (Array.isArray(value) ? value[0] : value) || "";

/**
 * The Households tab of `/beneficiaries` for the people template: `GET …/households` with the same
 * parameters as the old tab (`archived` from `scope`, `q`, `status`, limit/offset), first page on every filter change
 * (rows stay on screen while it loads), "Load more" appends. Out-of-order answers are dropped.
 */
export function useBeneficiaryHouseholds(charityId: Ref<string | undefined>, filters: Ref<FilterModel>) {
  const api = useApi();
  const toast = useToast();
  const rows = ref<BeneficiaryHousehold[]>([]);
  const total = ref(0);
  const loading = ref(true);
  const loadingMore = ref(false);
  const error = ref<string | null>(null);
  const hasMore = computed(() => rows.value.length < total.value);
  let seq = 0;

  function path(offset: number) {
    const params = new URLSearchParams();
    params.set("archived", single(filters.value.scope) === "archived" ? "true" : "false");
    const q = single(filters.value.q).trim();
    if (q) params.set("q", q);
    const status = single(filters.value.status);
    if ((HOUSEHOLD_STATUSES as readonly string[]).includes(status)) params.set("status", status);
    params.set("limit", String(HOUSEHOLD_PAGE_SIZE));
    params.set("offset", String(offset));
    return `/charities/${charityId.value}/households?${params}`;
  }

  async function reload() {
    if (!charityId.value) return;
    const id = ++seq;
    loading.value = true;
    try {
      const page = await api.get<{ count: number; results: BeneficiaryHousehold[] }>(path(0));
      if (id !== seq) return;
      rows.value = page.results;
      total.value = page.count;
      error.value = null;
    } catch (err) {
      if (id === seq) error.value = api.resolveError(err);
    } finally {
      if (id === seq) loading.value = false;
    }
  }

  async function loadMore() {
    if (!charityId.value || loadingMore.value) return;
    const id = seq;
    loadingMore.value = true;
    try {
      const page = await api.get<{ count: number; results: BeneficiaryHousehold[] }>(path(rows.value.length));
      if (id !== seq) return;
      rows.value = [...rows.value, ...page.results];
      total.value = page.count;
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      loadingMore.value = false;
    }
  }

  // Tenant: a switch empties the previous charity's rows in the same tick and invalidates reads still out; the new
  // read runs in the normal flush below (this watcher reads no permission: \`useCharity\` sets them after \`current\`).
  watch(charityId, (id, before) => {
    if (!before || id === before) return;
    seq++;
    [rows.value, total.value, error.value, loading.value, loadingMore.value] = [[], 0, null, true, false];
  }, { flush: "sync" });
  watch([charityId, () => JSON.stringify(filters.value)], () => void reload(), { immediate: true });

  return { rows, total, loading, loadingMore, error, hasMore, reload, loadMore };
}
