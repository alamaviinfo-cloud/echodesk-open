import { computed, ref, watch, type Ref } from "vue";
import type { FilterModel } from "~/utils/filterBar";
import { appendPage } from "~/utils/pagedList";
import { extraParams, peopleQuery, type PeopleExtraFilter, type PeopleKind, type PersonRow } from "~/utils/peopleKinds";

interface Page {
  count: number;
  results: unknown[];
}

const single = (value: FilterModel[string] | undefined) => (Array.isArray(value) ? value[0] : value) || undefined;

/**
 * Rows of one people kind for the list template: first page on every filter change (the rows on screen stay while
 * it loads), "Load more" appends. A reload of the same list (a saved record) keeps as many rows as were
 * loaded. Out-of-order answers are dropped, and no page is added while the list itself is being read.
 */
export function usePeopleList(
  kind: Ref<PeopleKind>,
  filters: Ref<FilterModel>,
  charityId: Ref<string | undefined>,
  extras: Ref<readonly PeopleExtraFilter[]> = ref([]),
) {
  const api = useApi();
  const toast = useToast();
  const rows = ref<PersonRow[]>([]);
  const total = ref(0);
  const loading = ref(true);
  const loadingMore = ref(false);
  const refreshing = ref(false);
  // Rows the server gave so far: the next page's offset (a row met twice is shown once but still counts here).
  const read = ref(0);
  const shownPath = ref("");
  const error = ref<string | null>(null);
  let seq = 0;

  const params = computed(() => ({ q: single(filters.value.q)?.trim(), status: single(filters.value.status) }));
  const extra = computed(() =>
    extraParams(extras.value, Object.fromEntries(extras.value.map((f) => [f.key, single(filters.value[f.key])]))),
  );

  function pathFor(offset: number): string {
    return `${kind.value.endpoint(charityId.value ?? "")}${peopleQuery(kind.value, params.value, offset, extra.value)}`;
  }

  async function fetchRows(offset: number): Promise<{ rows: PersonRow[]; count: number }> {
    const path = pathFor(offset);
    const answer = await api.get<Page | unknown[]>(path);
    const list = Array.isArray(answer) ? answer : answer.results;
    const count = Array.isArray(answer) ? answer.length : answer.count;
    return { rows: list.map(kind.value.toRow), count };
  }

  async function reload() {
    if (!charityId.value) return;
    const id = ++seq;
    const path = pathFor(0);
    const want = path === shownPath.value ? read.value : 0;
    loading.value = true;
    refreshing.value = true;
    loadingMore.value = false;
    try {
      const first = await fetchRows(0);
      let [found, got, count] = [first.rows, first.rows.length, first.count];
      while (id === seq && got < want && got < count) {
        const page = await fetchRows(got);
        if (!page.rows.length) break;
        found = appendPage(found, page.rows);
        got += page.rows.length;
        count = page.count;
      }
      if (id !== seq) return;
      rows.value = found;
      total.value = count;
      read.value = got;
      shownPath.value = path;
      error.value = null;
    } catch (err) {
      if (id !== seq) return;
      error.value = api.resolveError(err);
    } finally {
      if (id === seq) {
        loading.value = false;
        refreshing.value = false;
      }
    }
  }

  async function loadMore() {
    // After a failed filter change the rows are still the old list's: no page of the new one goes under them.
    if (refreshing.value || loadingMore.value || pathFor(0) !== shownPath.value) return;
    const id = seq;
    loadingMore.value = true;
    try {
      const page = await fetchRows(read.value);
      if (id !== seq) return;
      rows.value = appendPage(rows.value, page.rows);
      read.value += page.rows.length;
      // An empty page is the end, whatever the count says.
      total.value = page.rows.length ? page.count : read.value;
    } catch (err) {
      if (id === seq) toast.error(api.resolveError(err));
    } finally {
      if (id === seq) loadingMore.value = false;
    }
  }

  // Tenant: a switch empties the previous charity's rows in the same tick and invalidates reads still out; the new
  // read runs in the normal flush below (this watcher reads no permission: \`useCharity\` sets them after \`current\`).
  watch(charityId, (id, before) => {
    if (!before || id === before) return;
    seq++;
    [rows.value, total.value, error.value, loading.value, loadingMore.value] = [[], 0, null, true, false];
    [read.value, shownPath.value, refreshing.value] = [0, "", false];
  }, { flush: "sync" });
  watch([kind, params, extra, charityId], () => void reload(), { immediate: true, deep: true });
  // While a new filter is read the button stays (disabled); after it failed the old rows have no next page here.
  const hasMore = computed(() => kind.value.paged && read.value < total.value && (refreshing.value || pathFor(0) === shownPath.value));
  return { rows, total, loading, refreshing, loadingMore, error, hasMore, reload, loadMore };
}
