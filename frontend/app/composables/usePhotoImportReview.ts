import { computed, getCurrentScope, onScopeDispose, ref, toValue, type MaybeRefOrGetter } from "vue";
import type {
  PhotoImportDraft,
  PhotoImportField,
  PhotoImportGroup,
  PhotoImportGroupKind,
  PhotoImportResult,
  PhotoImportSchemaField,
} from "~/types/photoImport";
import { usePhotoImport } from "~/composables/usePhotoImport";
import { useOrphanStepUp } from "~/composables/useOrphanStepUp";
import { approveBlock, isWorking, pendingFields, POLL_MS, toPatchGroups, withValue } from "~/utils/photoImport";

export type ReviewBusy = "" | "save" | "approve" | "reject" | "delete" | "retry";

/**
 * Thrown instead of an answer (or a step-up demand) that comes after a charity or draft switch: it is not a step-up
 * error, so no step-up window opens for it, and its caller drops it.
 */
const VOIDED = new Error("photo-import: voided by a switch");

/** `request`, sent and answered only while `live()`: a late step-up demand never opens the window in what opened next. */
function heldTo<T>(request: () => Promise<T>, live: () => boolean): () => Promise<T> {
  return () => (live() ? request().catch((err: unknown) => { throw live() ? err : VOIDED; }) : Promise.reject(VOIDED));
}

/** A server refusal of the approval worth reloading for: the server's own counts are the truth. */
const RELOAD_AFTER = new Set(["error.photo_import.unsure_left", "error.photo_import.fix_errors_first", "error.photo_import.draft_not_ready"]);

/**
 * The review screen of one draft: the draft as the server sent it, a working copy of its groups that the person
 * edits, and the actions (save, approve, reject, delete, retry). Every request goes through the orphan step-up
 * (a document draft asks for it on each open). Values stay in this memory only and are dropped on leaving.
 * While the draft is queued or being read it is asked for again every few seconds.
 */
export function usePhotoImportReview(draftId: MaybeRefOrGetter<string>, charityId?: MaybeRefOrGetter<string | undefined>) {
  const client = usePhotoImport(charityId);
  const stepUp = useOrphanStepUp();

  const draft = ref<PhotoImportDraft | null>(null);
  const groups = ref<PhotoImportGroup[]>([]);
  const fresh = ref(new Set<string>());
  const dirty = ref(false);
  const loading = ref(false);
  const error = ref<string | null>(null);
  /** The step-up was cancelled: nothing of the draft is shown. */
  const locked = ref(false);
  const notFound = ref(false);
  const busy = ref<ReviewBusy>("");
  const actionError = ref<string | null>(null);
  /** What the approval wrote, with the importer's rows (they come only with the approval answer). */
  const approved = ref<PhotoImportResult | null>(null);
  let timer: ReturnType<typeof setTimeout> | null = null;
  let seq = 0;
  let newIds = 0;
  /** Bumped by `reset()`: an action answered after it is dropped. */
  let held = 0;

  function stopPolling() {
    if (timer) clearTimeout(timer);
    timer = null;
  }
  if (getCurrentScope()) onScopeDispose(stopPolling);

  function adopt(next: PhotoImportDraft) {
    draft.value = next;
    groups.value = structuredClone(next.groups);
    fresh.value = new Set();
    dirty.value = false;
    stopPolling();
    if (isWorking(next.status)) timer = setTimeout(() => void load(true), POLL_MS);
  }

  /** `quiet`: a background refresh (polling, an expired page link) keeps the screen as it is while it runs. */
  async function load(quiet = false) {
    const id = toValue(draftId);
    if (!id) return;
    const mine = ++seq;
    if (!quiet) loading.value = true;
    try {
      const next = await stepUp.run(heldTo(() => client.get(id), () => mine === seq));
      if (mine !== seq) return;
      if (!next) {
        locked.value = !draft.value;
        return;
      }
      locked.value = false;
      notFound.value = false;
      error.value = null;
      // A background refresh never throws away unsaved work.
      if (quiet && dirty.value) {
        draft.value = { ...next, groups: draft.value?.groups ?? next.groups };
        return;
      }
      adopt(next);
    } catch (err) {
      if (mine !== seq) return;
      notFound.value = (err as { status?: number } | null)?.status === 404;
      if (!quiet || !draft.value) error.value = client.resolveError(err);
    } finally {
      if (mine === seq) loading.value = false;
    }
  }

  /**
   * Tenant: another charity or another draft. Drops the draft, its
   * values and page links in the same tick, stops polling, gives up a step-up still asked (its request never runs) and
   * voids every read and action still out, so nothing of this draft shows or is sent in what opens next.
   */
  function reset() {
    seq += 1;
    held += 1;
    stopPolling();
    if (stepUp.open.value) stepUp.cancel();
    [draft.value, groups.value, fresh.value, dirty.value] = [null, [], new Set(), false];
    [loading.value, error.value, locked.value, notFound.value] = [false, null, false, false];
    [busy.value, actionError.value, approved.value] = ["", null, null];
  }

  // ── editing the working copy ──

  function update(groupId: string, change: (group: PhotoImportGroup) => PhotoImportGroup) {
    groups.value = groups.value.map((group) => (group.id === groupId ? change(group) : group));
    dirty.value = true;
  }
  const mapField = (groupId: string, key: string, change: (field: PhotoImportField) => PhotoImportField) =>
    update(groupId, (group) => ({ ...group, fields: group.fields.map((field) => (field.key === key && !field.hidden ? change(field) : field)) }));

  const setValue = (groupId: string, key: string, value: string) => mapField(groupId, key, (field) => withValue(field, value));
  /** Also "leave empty" for a field that could not be read, the only thing a viewer who may not see it can do. */
  const confirm = (groupId: string, key: string) =>
    update(groupId, (group) => ({
      ...group,
      fields: group.fields.map((field) => (field.key === key && (!field.hidden || field.unread) ? { ...field, confirmed: true } : field)),
    }));
  const clear = (groupId: string, key: string) => mapField(groupId, key, (field) => withValue(field, ""));

  function addField(groupId: string, spec: PhotoImportSchemaField) {
    update(groupId, (group) => group.fields.some((field) => field.key === spec.key) ? group : {
      ...group,
      fields: [...group.fields, {
        key: spec.key, value: "", page: null, box: null, unsure: false, confirmed: true, edited: true, sensitive: spec.sensitive, hidden: false,
      }],
    });
  }
  const removeField = (groupId: string, key: string) =>
    update(groupId, (group) => ({ ...group, fields: group.fields.filter((field) => field.key !== key || field.hidden) }));

  function addGroup(kind: PhotoImportGroupKind): string {
    const id = `new-${++newIds}`;
    fresh.value = new Set([...fresh.value, id]);
    groups.value = [...groups.value, { id, kind, fields: [], validation: { errors: [], warnings: [], duplicate: null } }];
    dirty.value = true;
    return id;
  }
  function removeGroup(groupId: string) {
    groups.value = groups.value.filter((group) => group.id !== groupId);
    dirty.value = true;
  }

  // ── actions ──

  async function act<T>(kind: ReviewBusy, request: () => Promise<T>): Promise<T | null> {
    if (busy.value) return null;
    const at = held;
    busy.value = kind;
    actionError.value = null;
    try {
      const answer = await stepUp.run(heldTo(request, () => at === held));
      return at === held ? answer : null;
    } catch (err) {
      if (at !== held) return null;
      actionError.value = client.resolveError(err);
      if (RELOAD_AFTER.has(String((err as { detail?: unknown } | null)?.detail ?? ""))) await load(true);
      return null;
    } finally {
      if (at === held) busy.value = "";
    }
  }

  async function save(): Promise<boolean> {
    const id = toValue(draftId);
    const next = await act("save", () => client.save(id, toPatchGroups(groups.value, fresh.value)));
    if (next) adopt(next);
    return !!next;
  }

  /** Saves first when there are unsaved edits; approves only when the server's fresh check leaves nothing open. */
  async function approve(onDuplicate?: "skip" | "create"): Promise<boolean> {
    if (dirty.value && !(await save())) return false;
    if (block.value) return false;
    const id = toValue(draftId);
    const answer = await act("approve", () => client.approve(id, draft.value?.mode === "list" ? onDuplicate ?? "skip" : undefined));
    if (!answer) return false;
    approved.value = answer.result;
    adopt(answer.draft);
    return true;
  }

  async function reject(): Promise<boolean> {
    const next = await act("reject", () => client.reject(toValue(draftId)));
    if (next) adopt(next);
    return !!next;
  }

  async function retry(): Promise<boolean> {
    const next = await act("retry", () => client.retry(toValue(draftId)));
    if (next) adopt(next);
    return !!next;
  }

  async function remove(): Promise<boolean> {
    const done = await act("delete", async () => {
      await client.remove(toValue(draftId));
      return true;
    });
    if (done) {
      stopPolling();
      draft.value = null;
      groups.value = [];
      dirty.value = false;
    }
    return !!done;
  }

  const pending = computed(() => pendingFields(groups.value).length);
  const block = computed(() =>
    approveBlock({ groups: groups.value, draftErrors: draft.value?.validation.errors ?? [], dirty: dirty.value, busy: !!busy.value }));

  return {
    draft, groups, dirty, loading, error, locked, notFound, busy, actionError, approved, pending, block, stepUp,
    load, reset, setValue, confirm, clear, addField, removeField, addGroup, removeGroup, save, approve, reject, retry, remove, stopPolling,
  };
}
