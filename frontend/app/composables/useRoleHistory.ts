import { computed, ref, watch } from "vue";
import type { Membership } from "~/types";
import { ROLE_HISTORY_PAGE, roleHistoryQuery, type AccessHistoryEntry } from "~/utils/roleHistory";

type HistoryState = "idle" | "loading" | "ready" | "error" | "forbidden";

/**
 * The role page's history: role and membership changes of the whole organization. It only asks when the server would
 * answer (the owner, `roles.assign` or `members.manage`). Choosing a person starts again from the first page;
 * `loadMore` appends the next one. `members` is the team list, for the filter and for a role's holders.
 */
export function useRoleHistory() {
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();

  const charityId = computed(() => charity.current.value?.id ?? "");
  const canRead = computed(() => charity.isOwner.value || charity.hasPermission("roles.assign") || charity.hasPermission("members.manage"));

  const person = ref("");
  const entries = ref<AccessHistoryEntry[]>([]);
  const members = ref<Membership[]>([]);
  const state = ref<HistoryState>("idle");
  const hasMore = ref(false);
  const loadingMore = ref(false);
  // Only the newest request may write: a slow first page must not land over a later filter's.
  let generation = 0;

  function fetchPage(offset: number): Promise<AccessHistoryEntry[]> {
    return api.get<AccessHistoryEntry[]>(`/rbac/charities/${encodeURIComponent(charityId.value)}/audit?${roleHistoryQuery(person.value, offset)}`);
  }

  function takePage(page: AccessHistoryEntry[]): AccessHistoryEntry[] {
    hasMore.value = page.length > ROLE_HISTORY_PAGE;
    return page.slice(0, ROLE_HISTORY_PAGE);
  }

  async function load(): Promise<void> {
    if (!charityId.value || !canRead.value) {
      entries.value = [];
      state.value = "idle";
      return;
    }
    const mine = ++generation;
    state.value = "loading";
    try {
      const page = await fetchPage(0);
      if (mine !== generation) return;
      entries.value = takePage(page);
      state.value = "ready";
    } catch (err) {
      if (mine !== generation) return;
      entries.value = [];
      hasMore.value = false;
      state.value = (err as { status?: number })?.status === 403 ? "forbidden" : "error";
    }
  }

  async function loadMore(): Promise<void> {
    if (!hasMore.value || loadingMore.value) return;
    const mine = generation;
    loadingMore.value = true;
    try {
      const page = await fetchPage(entries.value.length);
      if (mine !== generation) return;
      const seen = new Set(entries.value.map((row) => row.id));
      entries.value = [...entries.value, ...takePage(page).filter((row) => !seen.has(row.id))];
    } catch (err) {
      if (mine === generation) toast.error(api.resolveError(err));
    } finally {
      loadingMore.value = false;
    }
  }

  async function loadMembers(): Promise<void> {
    const id = charityId.value;
    if (!id || !canRead.value) return;
    try {
      const list = await api.get<Membership[]>(`/charities/${encodeURIComponent(id)}/members`);
      if (id === charityId.value) members.value = list;
    } catch {
      // The person filter stays empty; the history itself still reads.
      if (id === charityId.value) members.value = [];
    }
  }

  watch(person, () => void load());
  // After a charity switch the person's permissions arrive later: read once they allow it.
  watch(canRead, (can, before) => {
    if (!can || before) return;
    void load();
    void loadMembers();
  });
  watch(charityId, (next, prev) => {
    if (!prev || next === prev) return;
    members.value = [];
    if (person.value) person.value = "";
    else void load();
    void loadMembers();
  });

  return { canRead, person, entries, members, state, hasMore, loadingMore, load, loadMore, loadMembers };
}
