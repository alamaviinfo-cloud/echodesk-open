import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { isClient } from "~/utils/env";
import { formDraftStorageKey, readFormDraft, removeFormDraft, writeFormDraft, type StoredDraft } from "~/composables/useFormShell";

interface DraftOptions {
  /** The form's draft name (e.g. "assessment-new"); no draft without it. */
  key: () => string | undefined;
  /** The form's state, written as JSON. */
  value: () => unknown;
  /** Something differs from the empty form: only then is there a draft to keep. */
  dirty: () => boolean;
  restore: (value: unknown) => void;
}

const WRITE_DELAY_MS = 600;

/**
 * A long form's draft on this device: written a moment after each change while the form is dirty,
 * offered back when the form opens again ("Continue where I left off" / "Delete and start over"), removed after a save.
 * Scoped to the person and the organization the form was opened in: after a switch nothing more is written.
 */
export function useFormPageDraft(options: DraftOptions) {
  // A form without a draft name needs neither the organization nor the person (and tests mount it without them).
  const wanted = !!options.key();
  const charity = wanted ? useCharity() : null;
  const user = wanted ? useCurrentUser().user : null;
  /** A draft found on opening that the person has not answered yet: nothing is written over it meanwhile. */
  const offered = ref<StoredDraft | null>(null);
  /** When the draft on the device was last written (ISO); null when there is none. */
  const savedAt = ref<string | null>(null);
  let storageKey: string | null = null;
  let charityId: string | null = null;
  let timer: ReturnType<typeof setTimeout> | null = null;

  function open() {
    const key = options.key();
    charityId = charity?.current.value?.id ?? null;
    const userId = user?.value?.id;
    if (!key || !charityId || !userId) return;
    storageKey = formDraftStorageKey(userId, charityId, key);
    offered.value = readFormDraft(storageKey);
  }

  function write() {
    timer = null;
    if (!storageKey || offered.value || charity?.current.value?.id !== charityId) return;
    if (!options.dirty()) {
      removeFormDraft(storageKey);
      savedAt.value = null;
      return;
    }
    savedAt.value = writeFormDraft(storageKey, JSON.parse(JSON.stringify(options.value() ?? null)))?.at ?? null;
  }

  /** Write now what is waiting for the delay (leaving the page, closing the tab). */
  function flush() {
    if (!timer) return;
    clearTimeout(timer);
    write();
  }

  watch(() => JSON.stringify(options.value() ?? null), () => {
    if (!storageKey || offered.value) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(write, WRITE_DELAY_MS);
  });

  function resume() {
    const draft = offered.value;
    offered.value = null;
    if (!draft) return;
    options.restore(draft.value);
    savedAt.value = draft.at;
  }

  /** Forget the draft. Returns what was dropped, for an undo. */
  function discard(): StoredDraft | null {
    const dropped = offered.value ?? (storageKey ? readFormDraft(storageKey) : null);
    if (timer) clearTimeout(timer);
    timer = null;
    offered.value = null;
    savedAt.value = null;
    if (storageKey) removeFormDraft(storageKey);
    return dropped;
  }

  /** Put a dropped draft back and offer it again. */
  function undoDiscard(draft: StoredDraft) {
    if (!storageKey) return;
    writeFormDraft(storageKey, draft.value, new Date(draft.at));
    offered.value = draft;
  }

  onMounted(() => {
    open();
    if (isClient) window.addEventListener("pagehide", flush);
  });
  onBeforeUnmount(() => {
    flush();
    if (isClient) window.removeEventListener("pagehide", flush);
  });

  return { offered, savedAt, resume, discard, undoDiscard, flush, enabled: () => storageKey !== null };
}
