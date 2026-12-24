import { getCurrentScope, onScopeDispose, ref, shallowRef, watch, type Ref } from "vue";
import type { RecordPanel } from "~/composables/useRecordPanel";

export type PanelRecordState = "idle" | "loading" | "ready" | "error";

export interface PanelRecordOptions<T> {
  /** Reads the open record. Called only for the record the person opened (or stepped to), never for a neighbour. */
  load: (id: string) => Promise<T>;
  /**
   * The copy already in the loaded list, if it is enough to show (no request then). Only rows loaded in the current
   * charity: a page list must be emptied on a switch (as `useLibraryList` is). After a switch it is not asked until
   * one record has been read in the new charity.
   */
  listed?: (id: string) => T | null | undefined;
  resolveError?: (err: unknown) => string;
  /** The page's view permission (and any other gate): while false nothing is read, even for a deep link. */
  enabled?: () => boolean;
}

/** A closed panel keeps its record only while it slides out, so the body does not empty mid-animation. */
export const PANEL_RELEASE_MS = 250;

const charityOf = (recordKey: string) => recordKey.slice(0, recordKey.indexOf(":"));

/**
 * The open record of a `useRecordPanel`, with the privacy rules of on every record (or charity)
 * change the previous record is dropped at once, before anything renders, so nothing of it shows while the next one
 * loads; an answer that arrives for a record no longer open is thrown away; nothing is fetched ahead; after the panel
 * closes the record is released.
 */
export function usePanelRecord<T>(panel: RecordPanel, options: PanelRecordOptions<T>) {
  const record = shallowRef<T | null>(null) as Ref<T | null>;
  const state = ref<PanelRecordState>("idle");
  const error = ref("");
  let seq = 0;
  let releaseTimer: ReturnType<typeof setTimeout> | undefined;

  function release() {
    seq++;
    record.value = null;
    error.value = "";
    state.value = "idle";
  }

  // The charity just switched to, until one record has been read there: the page's list may still be the old one's.
  let freshIn = "";

  async function show(id: string) {
    const ticket = ++seq;
    record.value = null;
    error.value = "";
    const tenant = charityOf(panel.recordKey.value);
    const known = freshIn === tenant ? null : options.listed?.(id);
    if (known) {
      record.value = known;
      state.value = "ready";
      return;
    }
    state.value = "loading";
    try {
      const loaded = await options.load(id);
      if (ticket !== seq) return;
      record.value = loaded;
      state.value = "ready";
      if (freshIn === tenant) freshIn = "";
    } catch (err) {
      if (ticket !== seq) return;
      error.value = options.resolveError ? options.resolveError(err) : "";
      state.value = "error";
    }
  }

  // `sync`: the old record is gone in the same tick the key changes, before any render with the new id.
  // Nothing is read before the charity is known or while the page's gate is shut (a deep link without the permission).
  const allowed = () => options.enabled?.() ?? true;
  watch([panel.recordKey, allowed], ([key], [before]) => {
    clearTimeout(releaseTimer);
    // A charity switch never reads the old id in the new charity: `isOpen` is false there (useRecordPanel binds the
    // record to the charity it was opened in). Switching back to that charity opens it again and reads it again.
    const charitySwitched = before !== undefined && charityOf(before) !== "" && charityOf(key) !== charityOf(before);
    if (charitySwitched) freshIn = charityOf(key);
    if (panel.isOpen.value && charityOf(key) !== "" && allowed()) {
      void show(panel.id.value);
      return;
    }
    if (charitySwitched) return release();
    seq++;
    releaseTimer = setTimeout(release, PANEL_RELEASE_MS);
  }, { immediate: true, flush: "sync" });

  if (getCurrentScope()) onScopeDispose(() => {
    clearTimeout(releaseTimer);
    release();
  });

  /** Keeps the open record in step with a change made in the panel (never adopts another record). */
  function sync(changed: T, idOf: (value: T) => string) {
    if (panel.isOpen.value && idOf(changed) === panel.id.value) record.value = changed;
  }

  function reload() {
    if (panel.isOpen.value && allowed()) void show(panel.id.value);
  }

  return { record, state, error, sync, reload };
}
