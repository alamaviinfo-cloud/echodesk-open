import { computed, ref, type Ref, type WritableComputedRef } from "vue";

/**
 * Tab state kept in the URL query (`?tab=reports&sub=expenses`), so a refresh,
 * a shared link or the back button lands on the same tab. Unknown values fall
 * back to the default. Outside a router (unit tests) it is plain local state.
 */
export function useRouteTab<T extends string>(
  param: string,
  fallback: T,
  allowed?: Ref<readonly string[]> | readonly string[],
): WritableComputedRef<T> {
  const allowedList = () => (allowed ? ("value" in allowed ? allowed.value : allowed) : null);
  const isValid = (value: unknown): value is T =>
    typeof value === "string" && value !== "" && (!allowedList() || allowedList()!.includes(value));

  let route: ReturnType<typeof useRoute> | null = null;
  let router: ReturnType<typeof useRouter> | null = null;
  try {
    route = useRoute();
    router = typeof useRouter === "function" ? useRouter() : null;
  } catch {
    route = null;
  }

  if (!route || !router || !route.query) {
    const local = ref<T>(fallback) as Ref<T>;
    return computed({ get: () => local.value, set: (value) => (local.value = value) });
  }

  const r = route;
  const rt = router;
  return computed<T>({
    get() {
      const raw = r.query[param];
      return isValid(raw) ? raw : fallback;
    },
    set(value) {
      const query = { ...r.query };
      if (value === fallback) delete query[param];
      else query[param] = value;
      // replace, not push: switching tabs shouldn't flood the history stack.
      void rt.replace({ query });
    },
  });
}
