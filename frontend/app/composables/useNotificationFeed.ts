import type { AppNotification, NotificationsResponse } from "~/types";

/** Unread count shared by the bell, the phone tab and `/notifications`, so reading one place updates all. */
export function useNotificationUnread() {
  return useState<number>("notifications:unread", () => 0);
}

type FeedState = "loading" | "ready" | "error";

/**
 * The full notification list (`/notifications`): pages of `pageSize`, newest
 * first, "unread only" filter, and marking read — optimistic, so a tap never
 * waits for the server.
 */
export function useNotificationFeed(pageSize = 30) {
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();
  const unread = useNotificationUnread();

  const items = ref<AppNotification[]>([]);
  const hasMore = ref(false);
  const state = ref<FeedState>("loading");
  const loadingMore = ref(false);
  const unreadOnly = ref(false);
  // The organization `items` were read in: the panel shows a notification only from its own organization's list.
  const loadedFor = ref("");
  let request = 0;

  const base = () => `/charities/${charity.current.value?.id}/notifications`;
  const page = (offset: number) =>
    api.get<NotificationsResponse>(`${base()}?limit=${pageSize}&offset=${offset}${unreadOnly.value ? "&unread_only=true" : ""}`);

  /** First page. `quiet` (pull-to-refresh, filter change after the first load) keeps the rows on screen. */
  async function load(quiet = false) {
    const charityId = charity.current.value?.id;
    if (!charityId) return;
    const id = ++request;
    if (!quiet || state.value !== "ready") state.value = "loading";
    try {
      const res = await page(0);
      if (id !== request) return;
      items.value = res.results;
      loadedFor.value = charityId;
      hasMore.value = !!res.has_more;
      unread.value = res.unread;
      state.value = "ready";
    } catch (err) {
      if (id !== request) return;
      if (state.value === "ready") toast.error(api.resolveError(err));
      else state.value = "error";
    }
  }

  async function loadMore() {
    if (loadingMore.value || !hasMore.value || state.value !== "ready") return;
    loadingMore.value = true;
    const id = request;
    try {
      const res = await page(items.value.length);
      if (id !== request) return;
      // New notifications shift the offsets; skip rows already on screen.
      const seen = new Set(items.value.map((n) => n.id));
      items.value = [...items.value, ...res.results.filter((n) => !seen.has(n.id))];
      hasMore.value = !!res.has_more;
      unread.value = res.unread;
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      loadingMore.value = false;
    }
  }

  async function markRead(n: AppNotification) {
    if (n.read_at) return;
    n.read_at = new Date().toISOString();
    unread.value = Math.max(0, unread.value - 1);
    try {
      const res = await api.post<NotificationsResponse>(`${base()}/mark-read`, { ids: [n.id] });
      unread.value = res.unread;
    } catch {
      // Not worth a toast: the row simply shows as read until the next refresh.
    }
  }

  async function markAllRead() {
    const before = items.value.map((n) => n.read_at);
    const now = new Date().toISOString();
    items.value.forEach((n) => (n.read_at ??= now));
    const previous = unread.value;
    unread.value = 0;
    try {
      const res = await api.post<NotificationsResponse>(`${base()}/mark-read`, { ids: null });
      unread.value = res.unread;
    } catch (err) {
      items.value.forEach((n, i) => (n.read_at = before[i] ?? null));
      unread.value = previous;
      toast.error(api.resolveError(err));
    }
  }

  watch(unreadOnly, () => load(true));

  return { items, hasMore, state, loadingMore, unreadOnly, unread, loadedFor, load, loadMore, markRead, markAllRead };
}
