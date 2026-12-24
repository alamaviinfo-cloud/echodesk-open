import { getCurrentScope, onScopeDispose, type Ref } from "vue";
import { isStaleSave, useConflictSave, versionHeaders } from "~/composables/useConflictSave";

/**
 * What a record page's inline field gets back: `true` closes it (saved, nothing changed, or reloaded), `false` keeps
 * it open as typed (the conflict question was closed, or the page moved on), a string is the message to show.
 */
export type FieldSaveResult = boolean | string;
export type FieldSaver = (field: string, value: unknown, label: string) => Promise<FieldSaveResult>;

interface Versioned { updated_at?: string | null }

/**
 * one field of a record saved where it is shown.
 * Sends only that field with the version on screen (`If-Match`, the conflict choice of `useConflictSave`), puts the
 * answer back into `record`, and offers "Undo" in the toast, which writes the old value back with the new version.
 * Tenant: a save or an undo started in one organization never writes or shows anything once the page has moved on
 * (another organization or another record): `url()` and the organization are read once, at the start.
 */
export function useRecordFieldSave<T extends Versioned>(opts: {
  /** The record's address in the organization now on screen; null while there is none. */
  url: () => string | null;
  record: Ref<T | null>;
  charityId: () => string | undefined;
  /** "Reload" of the conflict choice. */
  reload: () => void | Promise<void>;
  /** Shapes an answer before it goes on screen (e.g. keeps values hidden that the record on screen hid). */
  shown?: (before: T, answer: T) => T;
}) {
  const api = useApi();
  const toast = useToast();
  const conflict = useConflictSave();
  const { t } = useI18n();

  // A page left behind (another record's page mounts a new instance) keeps its refs alive: it must stop acting.
  let alive = true;
  let undoToast: number | null = null;
  if (getCurrentScope()) {
    onScopeDispose(() => {
      alive = false;
      if (undoToast != null) toast.remove(undoToast);
    });
  }

  function stillHere(url: string, charity: string | undefined) {
    return alive && url === opts.url() && charity === opts.charityId();
  }

  function apply(url: string, charity: string | undefined, before: T, answer: T) {
    if (!stillHere(url, charity)) return false;
    const saved = opts.shown ? opts.shown(before, answer) : answer;
    opts.record.value = saved;
    return true;
  }

  const save: FieldSaver = async (field, value, label) => {
    const [url, charity, before] = [opts.url(), opts.charityId(), opts.record.value];
    if (!url || !before) return t("errors.generic");
    const previous = (before as Record<string, unknown>)[field] ?? null;
    if (same(previous, value)) return true;
    try {
      // The conflict question may be answered after a switch: neither its "overwrite" nor its "reload" acts then.
      const outcome = await conflict.save(
        before.updated_at,
        (headers) => (stillHere(url, charity) ? api.patch<T>(url, { [field]: value }, headers) : Promise.reject(MOVED)),
        () => (stillHere(url, charity) ? opts.reload() : undefined),
      );
      if (outcome.status === "cancelled") return false;
      if (outcome.status === "reloaded") return true;
      if (!apply(url, charity, before, outcome.value)) return false;
      // The record as shown (shaped by `shown`), so the undo judges hidden values by what the page shows.
      offerUndo(url, charity, field, previous, label, opts.record.value ?? outcome.value);
      return true;
    } catch (err) {
      if (err === MOVED || !stillHere(url, charity)) return false;
      return api.resolveError(err);
    }
  };

  function offerUndo(url: string, charity: string | undefined, field: string, previous: unknown, label: string, saved: T) {
    if (undoToast != null) toast.remove(undoToast);
    undoToast = toast.success(t("ui.record.saved", { label }), {
      action: {
        label: t("common.undo"),
        handler: async () => {
          if (!stillHere(url, charity)) return;
          try {
            const back = await api.patch<T>(url, { [field]: previous }, versionHeaders(saved.updated_at));
            if (apply(url, charity, saved, back)) toast.success(t("ui.record.undone"));
          } catch (err) {
            if (!stillHere(url, charity)) return;
            toast.error(isStaleSave(err) ? t("ui.record.undoStale") : api.resolveError(err));
          }
        },
      },
    });
  }

  return { save };
}

const MOVED = Symbol("moved");

function same(a: unknown, b: unknown): boolean {
  const norm = (v: unknown) => (v === undefined || v === "" ? null : v);
  return norm(a) === norm(b);
}
