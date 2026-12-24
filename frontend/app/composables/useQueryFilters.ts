import { computed, ref, type WritableComputedRef } from "vue";
import type { LocationQuery, LocationQueryRaw } from "vue-router";
import type { FilterModel, FilterValue } from "~/utils/filterBar";

export interface QueryFiltersOptions {
  /** Keys read as lists (repeated query values: `?status=a&status=b`). */
  arrays?: readonly string[];
  /** Query keys dropped whenever the filters change (the page number). Default `["page"]`. */
  reset?: readonly string[];
}

/** One key of the query as a filter value; empty values are left out. */
export function readQueryValue(query: LocationQuery, key: string, asList: boolean): FilterValue | undefined {
  const raw = query[key];
  const values = (Array.isArray(raw) ? raw : [raw]).filter((v): v is string => typeof v === "string" && v !== "");
  if (!values.length) return undefined;
  return asList ? values : values[0];
}

export function modelFromQuery(query: LocationQuery, keys: readonly string[], arrays: readonly string[] = []): FilterModel {
  const model: FilterModel = {};
  for (const key of keys) {
    const value = readQueryValue(query, key, arrays.includes(key));
    if (value !== undefined) model[key] = value;
  }
  return model;
}

/** The query after a filter change: other keys stay, the filter keys follow the model, `reset` keys go. */
export function queryWithModel(query: LocationQuery, keys: readonly string[], model: FilterModel, reset: readonly string[]): LocationQueryRaw {
  const next: LocationQueryRaw = { ...query };
  for (const key of [...keys, ...reset]) delete next[key];
  for (const key of keys) if (model[key] !== undefined) next[key] = model[key];
  return next;
}

/**
 * `UiFilterBar`'s model kept in the URL query, in the spirit of `useRouteTab`: a refresh, a shared link or the back
 * button shows the same filtered list. Writes use `router.replace` (filters should not flood the history). Outside
 * a router (unit tests) it is plain local state.
 */
export function useQueryFilters(keys: readonly string[], options: QueryFiltersOptions = {}): WritableComputedRef<FilterModel> {
  const arrays = options.arrays ?? [];
  const reset = options.reset ?? ["page"];
  let route: ReturnType<typeof useRoute> | null = null;
  let router: ReturnType<typeof useRouter> | null = null;
  try {
    route = useRoute();
    router = typeof useRouter === "function" ? useRouter() : null;
  } catch {
    route = null;
  }

  if (!route || !router || !route.query) {
    const local = ref<FilterModel>({});
    return computed({ get: () => local.value, set: (model) => (local.value = { ...model }) });
  }

  const r = route;
  const rt = router;
  return computed<FilterModel>({
    get: () => modelFromQuery(r.query, keys, arrays),
    set: (model) => void rt.replace({ query: queryWithModel(r.query, keys, model, reset), hash: r.hash }),
  });
}
