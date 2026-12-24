import { computed, onBeforeUnmount, reactive, ref } from "vue";
import { useUnsavedGuard } from "~/composables/useUnsavedGuard";

export type SaveState = "idle" | "saving" | "saved" | "error";

interface RowAutosaveOptions<P extends object = Record<string, unknown>> {
  /** Debounce per row, in ms. */
  delay?: number;
  onError?: (error: unknown) => void;
  /** Register beforeunload / route-leave guards while edits are unsaved. */
  guard?: boolean;
  /** Custom merge when combining consecutive patches for the same row. */
  merge?: (prev: P, next: Partial<P>) => P;
}

/**
 * Debounced autosave for editable rows (plan rows, report answers…).
 *
 * - At most one `save` call runs in flight per row; edits made meanwhile merge
 *   and flush sequentially after it settles.
 * - What the user typed is kept as a draft until the row's save settles with
 *   no newer edits, so a server response can't overwrite characters typed
 *   while the request was in flight.
 * - A failed row keeps its patch and draft and is marked in `failed`; the next
 *   edit (or `retry`) sends it again.
 */
export function useRowAutosave<P extends object>(
  save: (rowId: string, patch: P) => Promise<void>,
  options: RowAutosaveOptions<P> = {},
) {
  const delay = options.delay ?? 450;
  const merge = options.merge ?? ((prev: P, next: Partial<P>) => ({ ...prev, ...next }) as P);
  const pending = reactive(new Map<string, P>()) as Map<string, P>;
  const timers = new Map<string, ReturnType<typeof setTimeout>>();
  const inflight = new Map<string, Promise<void>>();
  const saving = reactive(new Set<string>()) as Set<string>;
  const failed = reactive(new Set<string>()) as Set<string>;
  const drafts = reactive<Record<string, string>>({});
  const lastResult = ref<"saved" | "error" | null>(null);

  const state = computed<SaveState>(() => {
    // A failed row keeps its patch in `pending` for the retry; that's an error, not a save in progress.
    const queued = [...pending.keys()].some((id) => !failed.has(id));
    if (saving.size > 0 || queued) return "saving";
    if (failed.size > 0) return "error";
    return lastResult.value ?? "idle";
  });
  const isDirty = computed(() => pending.size > 0 || saving.size > 0 || failed.size > 0);

  function draftKey(rowId: string, field: string) {
    return `${rowId}::${field}`;
  }

  /** Value to show in an input: the user's draft while it is unsettled, else the server value. */
  function draftOr<T>(rowId: string, field: string, fallback: T): T | string {
    const key = draftKey(rowId, field);
    return key in drafts ? drafts[key]! : fallback;
  }

  function clearRowDrafts(rowId: string) {
    for (const key of Object.keys(drafts)) if (key.startsWith(`${rowId}::`)) delete drafts[key];
  }

  /** Record an edit: keeps the raw text as a draft and schedules the merged patch. */
  function edit(rowId: string, field: keyof P & string, raw: string, value: P[keyof P] = raw as P[keyof P]) {
    drafts[draftKey(rowId, field)] = raw;
    schedule(rowId, { [field]: value } as unknown as Partial<P>);
  }

  function schedule(rowId: string, patch: Partial<P>) {
    const prev = pending.get(rowId);
    pending.set(rowId, prev ? merge(prev, patch) : ({ ...patch } as P));
    const timer = timers.get(rowId);
    if (timer) clearTimeout(timer);
    timers.set(rowId, setTimeout(() => void flush(rowId), delay));
  }

  async function flush(rowId: string): Promise<void> {
    const timer = timers.get(rowId);
    if (timer) clearTimeout(timer);
    timers.delete(rowId);

    const existing = inflight.get(rowId);
    if (existing) {
      await existing;
      if (pending.has(rowId) && !failed.has(rowId) && !timers.has(rowId)) {
        return flush(rowId);
      }
      return;
    }

    if (!pending.has(rowId)) return;

    const run = (async () => {
      while (pending.has(rowId)) {
        const patch = pending.get(rowId)!;
        pending.delete(rowId);
        saving.add(rowId);
        try {
          await save(rowId, patch);
          failed.delete(rowId);
          lastResult.value = "saved";
          if (!pending.has(rowId)) clearRowDrafts(rowId);
          // A new edit scheduled with a debounce waits for its timer instead of sending eagerly.
          if (timers.has(rowId)) break;
        } catch (error) {
          failed.add(rowId);
          lastResult.value = "error";
          // Keep the unsent values: newer edits win, older fields are retried with them.
          pending.set(rowId, merge(patch, (pending.get(rowId) ?? {}) as Partial<P>));
          options.onError?.(error);
          break;
        } finally {
          saving.delete(rowId);
        }
      }
    })();

    inflight.set(rowId, run);
    try {
      await run;
    } finally {
      if (inflight.get(rowId) === run) inflight.delete(rowId);
    }
  }

  function retry(rowId: string) {
    if (pending.has(rowId)) void flush(rowId);
  }

  async function flushAll() {
    const ids = new Set([...timers.keys(), ...pending.keys(), ...inflight.keys()]);
    await Promise.all([...ids].map(flush));
  }

  /** Drop unsent edits for a row (e.g. after it was reset or deleted). */
  function discard(rowId: string) {
    const timer = timers.get(rowId);
    if (timer) clearTimeout(timer);
    timers.delete(rowId);
    pending.delete(rowId);
    failed.delete(rowId);
    clearRowDrafts(rowId);
  }

  if (options.guard !== false) useUnsavedGuard(() => isDirty.value);
  // Leaving the tab/section must not swallow a debounced edit.
  onBeforeUnmount(() => void flushAll());

  return { state, isDirty, saving, failed, pending, drafts, draftOr, edit, schedule, flush, flushAll, retry, discard };
}
