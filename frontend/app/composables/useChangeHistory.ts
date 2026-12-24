import type { ApiError } from "~/types";
import type { ChangeEntry, ChangePage, HistoryQuery, HistoryStep, RevertResult } from "~/types/history";
import { fieldLabel } from "~/utils/fieldLabel";
import { entryName, groupSteps, historyQueryString, shareRecordNames } from "~/utils/history";

const PAGE_SIZE = 50;
const MAX_PAGE = 100;

type LoadState = "loading" | "ready" | "error";

function isConflict(err: unknown): boolean {
  const error = err as ApiError | null;
  return error?.status === 409 && error.detail === "error.history.conflict";
}

/**
 * One change-history list (the organization's, a record's or my own) with
 * "load more" paging and undo. `query()` returning null means "not now"
 * (e.g. a closed drawer).
 */
export function useChangeHistory(query: () => HistoryQuery | null) {
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();
  const dialog = useConfirm();
  const { t, te } = useI18n();

  const entries = ref<ChangeEntry[]>([]);
  const state = ref<LoadState>("loading");
  const error = ref("");
  const hasMore = ref(false);
  const loadingMore = ref(false);
  const refreshing = ref(false);
  /** The entry id or request id being undone. */
  const busyKey = ref<string | null>(null);
  const steps = computed<HistoryStep[]>(() => groupSteps(entries.value));
  /** The organization the entries on screen were read in ("" before the first answer). */
  const loadedFor = ref("");
  let seq = 0;

  // Tenant: a switch drops the other organization's changes in the same tick and ignores their late answers.
  const charityId = () => charity.current.value?.id ?? "";
  watch(charityId, () => {
    seq += 1;
    entries.value = [];
    hasMore.value = false;
    loadedFor.value = "";
    state.value = "loading";
    refreshing.value = false;
  }, { flush: "sync" });

  const base = () => `/charities/${charity.current.value?.id}/history`;

  function fetchPage(filters: HistoryQuery, offset: number, limit = PAGE_SIZE) {
    return api.get<ChangePage>(`${base()}?${historyQueryString({ ...filters, limit, offset })}`);
  }

  /** `quiet` keeps the current list on screen (a new filter, a refresh after an undo). */
  async function load(quiet = false, limit = PAGE_SIZE) {
    const filters = query();
    if (!filters || !charity.current.value?.id) return;
    const id = ++seq;
    const owner = charityId();
    const keep = quiet && state.value === "ready";
    if (keep) refreshing.value = true;
    else state.value = "loading";
    try {
      const page = await fetchPage(filters, 0, limit);
      if (id !== seq) return;
      entries.value = shareRecordNames(page.results);
      hasMore.value = page.has_more;
      loadedFor.value = owner;
      state.value = "ready";
    } catch (err) {
      if (id !== seq) return;
      if (keep) toast.error(api.resolveError(err));
      else {
        error.value = api.resolveError(err);
        state.value = "error";
      }
    } finally {
      if (id === seq) refreshing.value = false;
    }
  }

  async function loadMore() {
    const filters = query();
    if (!filters || loadingMore.value || !hasMore.value) return;
    const id = seq;
    loadingMore.value = true;
    try {
      const page = await fetchPage(filters, entries.value.length);
      if (id !== seq) return;
      // New changes shift the offsets; skip rows we already show.
      const known = new Set(entries.value.map((entry) => entry.id));
      entries.value = shareRecordNames([...entries.value, ...page.results.filter((entry) => !known.has(entry.id))]);
      hasMore.value = page.has_more;
    } catch (err) {
      if (id === seq) toast.error(api.resolveError(err));
    } finally {
      loadingMore.value = false;
    }
  }

  const recordName = (entry: ChangeEntry) => entryName(entry, t, te);

  /** Undo; when the record changed again since, ask before overwriting those later changes too. */
  async function send(path: string, subject: string): Promise<RevertResult | null> {
    try {
      return await api.post<RevertResult>(path, {});
    } catch (err) {
      if (!isConflict(err)) throw err;
      const ok = await dialog.confirm({
        title: t("history.revert.conflictTitle"),
        message: t("history.revert.conflict"),
        confirmText: t("history.revert.force"),
        subject,
        danger: true,
      });
      return ok ? api.post<RevertResult>(path, { force: true }) : null;
    }
  }

  function report(result: RevertResult) {
    toast.success(t("history.revert.done", { n: result.reverted }, result.reverted));
    if (result.skipped) toast.warning(t("history.revert.skipped", { n: result.skipped }, result.skipped));
    if (result.lost_fields.length) {
      const fields = result.lost_fields.map((field) => fieldLabel(field, t, te)).join(", ");
      toast.warning(t("history.revert.lostFields", { fields }));
    }
  }

  async function run(key: string, path: string, subject: string): Promise<boolean> {
    if (busyKey.value) return false;
    busyKey.value = key;
    const owner = charityId();
    try {
      const result = await send(path, subject);
      // Answered after a switch: the list on screen belongs to another organization now.
      if (!result || owner !== charityId()) return false;
      report(result);
      // Undo adds entries on top; reload enough rows to keep what was already open.
      await load(true, Math.min(MAX_PAGE, Math.max(PAGE_SIZE, entries.value.length + result.reverted)));
      return true;
    } catch (err) {
      toast.error(api.resolveError(err));
      return false;
    } finally {
      busyKey.value = null;
    }
  }

  /** `ask` (the glass design's panel): a named confirmation first, focus on Cancel. */
  async function revertEntry(entry: ChangeEntry, options: { ask?: boolean } = {}): Promise<boolean> {
    const path = `${base()}/${entry.id}/revert`;
    if (options.ask && busyKey.value) return false;
    if (options.ask) {
      const ok = await dialog.confirm({
        message: t("history.cam.undoAsk", { name: recordName(entry) }),
        confirmText: t("history.undo"),
        verb: t("history.undo"),
        subject: recordName(entry),
        danger: true,
      });
      if (!ok) return false;
    }
    return run(entry.id, path, recordName(entry));
  }

  async function revertStep(step: HistoryStep): Promise<boolean> {
    const n = step.revertable.length;
    const path = `${base()}/requests/${step.requestId}/revert`;
    const ok = await dialog.confirm({
      message: t("history.revert.confirmAll", { n }, n),
      confirmText: t("history.undoAll"),
      // The short verb: the long "undo all" with a record name does not fit the 400 px confirm card.
      verb: t("history.undo"),
      subject: recordName(step.entries[0]!),
      danger: true,
    });
    if (!ok) return false;
    return run(step.requestId, path, recordName(step.entries[0]!));
  }

  return { entries, steps, loadedFor, state, error, hasMore, loadingMore, refreshing, busyKey, load, loadMore, revertEntry, revertStep };
}
