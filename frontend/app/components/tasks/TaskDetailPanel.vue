<script setup lang="ts">
import { useHistoryUndo } from "~/composables/useHistoryUndo";
import { nextTick, onBeforeUnmount, useId } from "vue";
import type { TaskBoardDetail, TaskDetail, TaskLabel } from "~/types";
import TaskAttachmentList from "./TaskAttachmentList.vue";
import TaskDependencyList from "./TaskDependencyList.vue";
import TaskDetailToolbar from "./TaskDetailToolbar.vue";
import TaskComments from "./TaskComments.vue";
import TaskMetaFields from "./TaskMetaFields.vue";
import TaskSubtaskList from "./TaskSubtaskList.vue";
import TaskTitleField from "./TaskTitleField.vue";
import { useRowAutosave } from "~/composables/useAutosave";
import { useConflictSave } from "~/composables/useConflictSave";
import { scopedSessionDraftKey } from "~/composables/useSessionDraft";
import { CLIENT_HEADERS } from "~/utils/authSync";
import { clearSessionDraft, readSessionDraft, writeSessionDraft } from "~/utils/quickFlowStore";
import { canCompleteTask } from "~/utils/taskUi";

const props = defineProps<{
  charityId: string;
  taskId: string | null;
  /** Board context for section/dependency pickers (optional). */
  board?: TaskBoardDetail | null;
}>();

const emit = defineEmits<{
  close: [];
  /** The open task changed on the server — callers update that row in place. */
  changed: [task: TaskDetail];
  /** A new task exists (duplicate) — callers refresh their list in the background. */
  created: [taskId: string];
  deleted: [taskId: string];
  "open-task": [id: string];
}>();

const { t } = useI18n();
const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const undo = useHistoryUndo();
const { celebrateAt } = useCelebrate();
const auth = typeof useAuth === "function" ? useAuth() : null;
const apiBase = useRuntimeConfig().public.apiBase as string;
const descriptionId = useId();

const task = ref<TaskDetail | null>(null);
const refreshing = ref(false);
const mutatingCount = ref(0);
const completing = ref(false);
const duplicating = ref(false);
const labels = ref<TaskLabel[]>([]);
const descriptionDraft = ref("");
const scroller = ref<HTMLElement | null>(null);
const titleField = ref<InstanceType<typeof TaskTitleField> | null>(null);
let pickersLoaded = false;
let loadSeq = 0;
let writeSeq = 0;
/** Bumped by every write and every task shown: a quiet re-fetch that started before one is stale. */
let revision = 0;
const lastAppliedSeqByTask = new Map<string, number>();
const pendingByTask = new Map<string, Record<string, unknown>>();
const serverTaskById = new Map<string, TaskDetail>();
/**
 * The task version (`updated_at`) each PATCH says it last saw (`If-Match`). It moves forward with every reply
 * this panel gets (own saves, loads), so one person's consecutive saves never conflict with each other.
 */
const versionByTask = new Map<string, string>();
const conflictSave = useConflictSave();
/** Thrown into the autosave queue when the person closes the stale-save question: the edits stay unsent. */
class StaleSaveKept extends Error {}

function noteVersion(detail: TaskDetail) {
  if (!detail?.id || !detail.updated_at) return;
  const seen = versionByTask.get(detail.id);
  if (!seen || !(Date.parse(detail.updated_at) < Date.parse(seen))) versionByTask.set(detail.id, detail.updated_at);
}
const draftRestored = ref(false);
let hydratingDescription = false;

interface TaskDescDraft {
  text: string;
  base: string;
}

function mergeTaskPatch(prev: Record<string, unknown>, next: Record<string, unknown>): Record<string, unknown> {
  const merged: Record<string, unknown> = { ...prev, ...next };
  if (prev.custom_values || next.custom_values) {
    merged.custom_values = {
      ...((prev.custom_values as Record<string, unknown> | undefined) ?? {}),
      ...((next.custom_values as Record<string, unknown> | undefined) ?? {}),
    };
  }
  return merged;
}

function applyPatchLocally(detail: TaskDetail, data: Record<string, unknown>): TaskDetail {
  const next: TaskDetail = { ...detail };
  if (Array.isArray(data.label_ids)) {
    const byId = new Map<string, TaskLabel>();
    for (const l of detail.labels) byId.set(l.id, l);
    for (const l of labels.value) byId.set(l.id, l);
    next.labels = (data.label_ids as string[]).map((id) => byId.get(id)).filter((l): l is TaskLabel => !!l);
  }
  if (data.custom_values && typeof data.custom_values === "object") {
    next.custom_values = { ...detail.custom_values, ...(data.custom_values as Record<string, unknown>) };
  }
  for (const [k, v] of Object.entries(data)) {
    if (k === "label_ids" || k === "custom_values") continue;
    (next as unknown as Record<string, unknown>)[k] = v;
  }
  return next;
}

function descDraftKey(id: string): string | null {
  return scopedSessionDraftKey(props.charityId ? `task-desc:${props.charityId}:${id}` : null);
}

function readDescDraft(id: string): TaskDescDraft | null {
  const k = descDraftKey(id);
  const raw = k ? readSessionDraft<TaskDescDraft | string>(k) : null;
  if (!raw || typeof raw !== "object" || typeof raw.text !== "string" || typeof raw.base !== "string") return null;
  return raw;
}

function writeDescDraft(id: string, text: string, base: string): void {
  const k = descDraftKey(id);
  if (k) writeSessionDraft<TaskDescDraft>(k, { text, base });
}

function clearDescDraft(id: string): void {
  const k = descDraftKey(id);
  if (k) clearSessionDraft(k);
}

const patchQueue = useRowAutosave<Record<string, unknown>>(
  async (id, patchData) => {
    let seq = 0;
    // Someone else saved first (409): the queue for this task waits on the question; edits made meanwhile stay queued.
    const outcome = await conflictSave.save(
      versionByTask.get(id),
      (headers) => {
        seq = ++writeSeq;
        return api.patch<TaskDetail>(`/charities/${props.charityId}/tasks/${id}`, patchData, headers);
      },
      () => reloadAfterConflict(id),
    );
    if (outcome.status === "reloaded") return;
    if (outcome.status === "cancelled") throw new StaleSaveKept();
    const updated = outcome.value;
    if ("description" in patchData && (task.value?.id !== id || descriptionDraft.value === patchData.description)) {
      clearDescDraft(id);
      if (task.value?.id === id) draftRestored.value = false;
    }
    const stillQueued = patchQueue.pending.get(id);
    if (stillQueued) pendingByTask.set(id, mergeTaskPatch({}, stillQueued));
    else pendingByTask.delete(id);
    applyUpdate(updated, seq);
  },
  {
    delay: 0,
    guard: true,
    merge: mergeTaskPatch,
    onError: (err) => {
      if (err instanceof StaleSaveKept) return; // the person chose to keep their values; the failed bar offers retry
      toast.error(api.resolveError(err));
    },
  },
);

const currentTaskFailed = computed(() => !!task.value && patchQueue.failed.has(task.value.id));
const currentTaskSaving = computed(() => !!task.value && patchQueue.saving.has(task.value.id));

function withPendingOverlay(detail: TaskDetail): TaskDetail {
  const queued = patchQueue.pending.get(detail.id);
  const pending = pendingByTask.get(detail.id);
  const overlay = pending || queued ? mergeTaskPatch(pending ?? {}, queued ?? {}) : null;
  return overlay ? applyPatchLocally(detail, overlay) : detail;
}

/** Reload after a stale save: drop this task's unsent edits (the question warned) and show the server's version. */
async function reloadAfterConflict(id: string) {
  patchQueue.discard(id);
  pendingByTask.delete(id);
  clearDescDraft(id);
  lastAppliedSeqByTask.set(id, ++writeSeq); // an older reply still on its way must not put back the old version
  revision++;
  try {
    const detail = await api.get<TaskDetail>(`/charities/${props.charityId}/tasks/${id}`);
    versionByTask.set(id, detail.updated_at);
    serverTaskById.set(id, detail);
    const resolved = withPendingOverlay(detail); // only edits made after the reload started
    if (task.value?.id === id) {
      hydratingDescription = true;
      descriptionDraft.value = resolved.description;
      draftRestored.value = false;
      hydratingDescription = false;
      task.value = resolved;
      revision++;
    }
    emit("changed", resolved);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function retryFailedPatch() {
  if (task.value && !patchQueue.saving.has(task.value.id)) patchQueue.retry(task.value.id);
}

function discardFailedPatch() {
  const id = task.value?.id;
  if (!id || patchQueue.saving.has(id)) return;
  patchQueue.discard(id);
  pendingByTask.delete(id);
  const confirmed = serverTaskById.get(id);
  if (confirmed) {
    hydratingDescription = true;
    clearDescDraft(id);
    descriptionDraft.value = confirmed.description;
    draftRestored.value = false;
    hydratingDescription = false;
    task.value = confirmed;
    revision++;
    emit("changed", confirmed);
  }
}

const saving = computed(() => mutatingCount.value + patchQueue.saving.size);

const canManage = computed(() => charity.hasPermission("tasks.manage"));
const canDelete = computed(() => charity.hasPermission("tasks.delete") || canManage.value);
const canComplete = computed(
  () => !!task.value && canCompleteTask(task.value, charity.permissions.value?.membership_id, canManage.value),
);
const busy = computed(() => refreshing.value || saving.value > 0);
const taskUrl = computed(() => `/charities/${props.charityId}/tasks/${task.value?.id}`);

watch(
  () => props.taskId,
  (id, prevId) => {
    if (prevId && prevId !== id && task.value?.id === prevId) saveDescription();
    if (!id) {
      saveDescription();
      return; // the last task stays rendered while the drawer slides out
    }
    const sameTask = task.value?.id === id;
    if (!sameTask) task.value = null;
    void load(id, { background: sameTask });
    if (!pickersLoaded) void loadPickers();
  },
  { immediate: true }, // the page may mount the panel with a task already chosen (?task= deep link)
);

/** A background load keeps the current content (and scroll position) on screen. */
async function load(id: string, { background = false } = {}) {
  const seq = ++loadSeq;
  const startRevision = revision;
  if (background) refreshing.value = true;
  try {
    const detail = await api.get<TaskDetail>(`/charities/${props.charityId}/tasks/${id}`);
    if (seq === loadSeq && (!background || revision === startRevision)) {
      noteVersion(detail);
      serverTaskById.set(detail.id, detail);
      setTask(withPendingOverlay(detail));
    }
  } catch (err) {
    if (seq !== loadSeq) return;
    toast.error(api.resolveError(err));
    if (!background) emit("close");
  } finally {
    if (seq === loadSeq) refreshing.value = false;
  }
}

async function loadPickers() {
  pickersLoaded = true;
  try {
    labels.value = await api.get<TaskLabel[]>(`/charities/${props.charityId}/task-labels`);
  } catch {
    pickersLoaded = false; // pickers degrade gracefully; try again next time
  }
}

function setTask(detail: TaskDetail) {
  const previous = task.value;
  const switched = previous?.id !== detail.id;
  hydratingDescription = true;
  if (switched) {
    draftRestored.value = false;
    const serverDesc = serverTaskById.get(detail.id)?.description ?? detail.description;
    if (detail.description !== serverDesc) {
      descriptionDraft.value = detail.description;
    } else {
      const saved = canManage.value ? readDescDraft(detail.id) : null;
      if (saved && saved.base === detail.description && saved.text !== detail.description) {
        descriptionDraft.value = saved.text;
        draftRestored.value = true;
      } else {
        if (saved) clearDescDraft(detail.id);
        descriptionDraft.value = detail.description;
      }
    }
  } else if (descriptionDraft.value === (previous?.description ?? "")) {
    // Keep a description the user is still typing.
    descriptionDraft.value = detail.description;
  }
  hydratingDescription = false;
  task.value = detail;
  revision++;
  if (switched) void nextTick(() => scroller.value?.scrollTo?.({ top: 0 }));
}

function discardDescriptionDraft() {
  const current = task.value;
  if (!current) return;
  hydratingDescription = true;
  clearDescDraft(current.id);
  descriptionDraft.value = serverTaskById.get(current.id)?.description ?? current.description;
  draftRestored.value = false;
  hydratingDescription = false;
}

watch(descriptionDraft, (val) => {
  if (hydratingDescription || !task.value || !canManage.value) return;
  const base = serverTaskById.get(task.value.id)?.description ?? task.value.description;
  if (val !== base) writeDescDraft(task.value.id, val, base);
  else {
    clearDescDraft(task.value.id);
    draftRestored.value = false;
  }
});

/** The server returned the updated task: show it (if still open) and tell the caller. */
function applyUpdate(detail: TaskDetail, seq?: number) {
  noteVersion(detail); // even an out-of-order reply is a version this person saved
  if (seq !== undefined) {
    const prevSeq = lastAppliedSeqByTask.get(detail.id) ?? 0;
    if (seq < prevSeq) return;
    lastAppliedSeqByTask.set(detail.id, seq);
  }
  serverTaskById.set(detail.id, detail);
  const resolved = withPendingOverlay(detail);
  if (resolved.id === props.taskId) setTask(resolved);
  emit("changed", resolved);
}

async function mutate(request: () => Promise<TaskDetail>) {
  const seq = ++writeSeq;
  revision++;
  mutatingCount.value++;
  try {
    applyUpdate(await request(), seq);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    mutatingCount.value--;
  }
}

function patchFor(id: string, data: Record<string, unknown>) {
  const prev = pendingByTask.get(id) ?? {};
  pendingByTask.set(id, mergeTaskPatch(prev, data));
  if (task.value?.id === id) task.value = applyPatchLocally(task.value, data);
  revision++;
  patchQueue.schedule(id, data);
  void patchQueue.flush(id);
}

function patch(data: Record<string, unknown>) {
  if (task.value) patchFor(task.value.id, data);
}

function addAssignee(payload: { type: "member" | "volunteer"; id: string }) {
  if (task.value) void mutate(() => api.post<TaskDetail>(`${taskUrl.value}/assignees`, payload));
}

function removeAssignee(payload: { type: "member" | "volunteer"; id: string }) {
  if (task.value) void mutate(() => api.delete<TaskDetail>(`${taskUrl.value}/assignees/${payload.type}/${payload.id}`));
}

// Optimistic: the button flips and the confetti fires before the server answers.
async function toggleComplete(event: MouseEvent) {
  const before = task.value;
  if (!before || completing.value || !canComplete.value) return;
  const completed = !before.is_completed;
  const seq = ++writeSeq;
  revision++;
  task.value = { ...before, is_completed: completed };
  if (completed) celebrateAt(event);
  completing.value = true;
  try {
    applyUpdate(await api.post<TaskDetail>(`/charities/${props.charityId}/tasks/${before.id}/complete`, { completed }), seq);
  } catch (err) {
    if (task.value?.id === before.id) task.value = { ...task.value, is_completed: before.is_completed };
    toast.error(api.resolveError(err));
  } finally {
    completing.value = false;
  }
}

/** Something inside the task changed server-side (its subtasks): reload it in place. */
async function reloadInPlace() {
  const current = task.value;
  if (!current) return;
  await load(current.id, { background: true });
  const fresh = task.value;
  if (!fresh || fresh.id !== current.id || fresh === current) return;
  // The last subtask can complete the task itself.
  if (!current.is_completed && fresh.is_completed) celebrateAt(null);
  emit("changed", fresh);
}

function saveDescription() {
  if (canManage.value && task.value && descriptionDraft.value !== task.value.description) {
    patchFor(task.value.id, { description: descriptionDraft.value });
  }
}

const KEEPALIVE_MAX_BYTES = 60_000;

function flushDescriptionOnPagehide() {
  const current = task.value;
  if (!canManage.value || !current || descriptionDraft.value === current.description) return;
  const draft = descriptionDraft.value;
  // Serialize with any in-flight queue PATCH for this task instead of racing it.
  if (patchQueue.saving.has(current.id)) {
    patchFor(current.id, { description: draft });
    return;
  }
  const body = JSON.stringify({ description: draft });
  const byteLength = typeof TextEncoder !== "undefined" ? new TextEncoder().encode(body).length : body.length;
  const token = auth?.accessToken?.value ?? null;
  if (!token || typeof fetch !== "function" || byteLength > KEEPALIVE_MAX_BYTES) {
    patchFor(current.id, { description: draft });
    return;
  }
  const serverDesc = current.description;
  task.value = applyPatchLocally(current, { description: draft });
  revision++;
  const seq = ++writeSeq;
  try {
    void fetch(`${apiBase}/charities/${props.charityId}/tasks/${current.id}`, {
      method: "PATCH",
      keepalive: true,
      credentials: "include",
      headers: { "Content-Type": "application/json", ...CLIENT_HEADERS, Authorization: `Bearer ${token}` },
      body,
    })
      .then(async (res) => {
        if (!res.ok) {
          if (task.value?.id === current.id && task.value.description === draft) {
            task.value = applyPatchLocally(task.value, { description: serverDesc });
          }
          return;
        }
        const updated = (await res.json()) as TaskDetail;
        if (task.value?.id !== current.id || descriptionDraft.value === draft) {
          clearDescDraft(current.id);
          if (task.value?.id === current.id) draftRestored.value = false;
        }
        applyUpdate(updated, seq);
      })
      .catch(() => {
        if (task.value?.id === current.id && task.value.description === draft) {
          task.value = applyPatchLocally(task.value, { description: serverDesc });
        }
      });
  } catch {
    task.value = applyPatchLocally(task.value, { description: serverDesc });
    patchFor(current.id, { description: draft });
  }
}

function onVisibilityChange() {
  if (typeof document !== "undefined" && document.visibilityState === "hidden") {
    saveDescription();
  }
}

if (typeof window !== "undefined") {
  window.addEventListener("pagehide", flushDescriptionOnPagehide);
  document.addEventListener("visibilitychange", onVisibilityChange);
}

onBeforeUnmount(() => {
  if (typeof window !== "undefined") {
    window.removeEventListener("pagehide", flushDescriptionOnPagehide);
    document.removeEventListener("visibilitychange", onVisibilityChange);
  }
  saveDescription();
});

function onLabelCreated(label: TaskLabel) {
  labels.value = [...labels.value, label];
}

async function duplicateTask() {
  if (!task.value || duplicating.value) return;
  duplicating.value = true;
  try {
    const copy = await api.post<TaskDetail>(`${taskUrl.value}/duplicate`, {});
    toast.success(t("tasks.duplicated"));
    emit("created", copy.id);
    emit("open-task", copy.id);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    duplicating.value = false;
  }
}

async function deleteTask() {
  const current = task.value;
  if (!current) return;
  if (!(await dialog.confirm({ message: t("tasks.deleteTaskConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await api.delete(`/charities/${props.charityId}/tasks/${current.id}`);
    clearDescDraft(current.id);
    patchQueue.discard(current.id);
    pendingByTask.delete(current.id);
    emit("deleted", current.id);
    emit("close");
    // Undo is the change history's own undo; the task is back, so callers refresh as for a new one.
    void undo.deleted(t("tasks.taskDeleted"), "tasks.Task", current.id, () => emit("created", current.id));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

let closingFailed = false;

async function confirmCloseWithFailedPatch() {
  const id = task.value?.id;
  if (!id) return;
  closingFailed = true;
  try {
    const discard = await dialog.confirm({
      title: t("common.discardTitle"),
      message: t("common.discardMessage"),
      confirmText: t("common.discard"),
      cancelText: t("common.keepEditing"),
      danger: true,
    });
    if (!discard || task.value?.id !== id || patchQueue.saving.has(id)) return;
    discardFailedPatch();
    emit("close");
  } finally {
    closingFailed = false;
  }
}

// Esc / backdrop / close button. Esc while editing the title only reverts the edit.
function requestClose() {
  if (titleField.value?.cancelIfEditing()) return;
  if (currentTaskFailed.value) {
    if (closingFailed || currentTaskSaving.value) return;
    void confirmCloseWithFailedPatch();
    return;
  }
  saveDescription();
  emit("close");
}
</script>

<template>
  <UiDrawer :open="!!taskId" :title="t('tasks.detailTitle')" width-class="sm:w-[480px]" @close="requestClose">
    <div v-if="!task" class="flex-1 space-y-5 px-5 py-4" role="status" :aria-label="t('common.loading')" data-testid="panel-skeleton">
      <UiSkeleton class="h-8 w-28" />
      <UiSkeleton class="h-7 w-3/4" />
      <div class="space-y-3">
        <UiSkeleton v-for="i in 5" :key="i" class="h-5" :class="i % 2 ? 'w-full' : 'w-2/3'" />
      </div>
      <UiSkeleton class="h-24 w-full" />
    </div>

    <template v-else>
      <TaskDetailToolbar
        :task="task"
        :can-manage="canManage"
        :can-delete="canDelete"
        :can-complete="canComplete"
        :busy="busy"
        :completing="completing"
        :duplicating="duplicating"
        @toggle-complete="toggleComplete"
        @open-task="emit('open-task', $event)"
        @duplicate="duplicateTask"
        @delete="deleteTask"
      />

      <div ref="scroller" data-testid="panel-body" class="flex-1 space-y-5 overflow-y-auto px-5 py-4" :aria-busy="busy || undefined">
        <div
          v-if="currentTaskFailed"
          role="alert"
          data-testid="task-save-failed"
          class="flex flex-wrap items-center justify-between gap-2 rounded-v2-md border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger"
        >
          <span class="font-medium">{{ t("common.saveFailed") }}</span>
          <div class="flex items-center gap-3">
            <button
              type="button"
              data-testid="task-save-retry"
              :disabled="currentTaskSaving"
              class="font-medium underline underline-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
              @click="retryFailedPatch"
            >
              {{ t("common.retry") }}
            </button>
            <button
              type="button"
              data-testid="task-save-discard"
              :disabled="currentTaskSaving"
              class="underline underline-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
              @click="discardFailedPatch"
            >
              {{ t("common.undo") }}
            </button>
          </div>
        </div>

        <TaskTitleField
          ref="titleField"
          :title="task.title"
          :readonly="!canManage"
          :completed="task.is_completed"
          @save="(title) => patch({ title })"
        />

        <TaskMetaFields
          :charity-id="charityId"
          :task="task"
          :board="board"
          :can-manage="canManage"
          :labels="labels"
          @patch="patch"
          @add-assignee="addAssignee"
          @remove-assignee="removeAssignee"
          @label-created="onLabelCreated"
        />

        <TaskDependencyList
          :charity-id="charityId"
          :task="task"
          :board="board"
          :can-manage="canManage"
          @updated="applyUpdate"
          @open-task="emit('open-task', $event)"
        />

        <section>
          <label :for="descriptionId" class="mb-1.5 block text-xs font-semibold uppercase text-muted-foreground">{{ t("common.description") }}</label>
          <div
            v-if="draftRestored"
            role="status"
            data-testid="draft-restored"
            class="mb-1.5 flex items-center justify-between gap-2 rounded-v2-md border border-border bg-muted px-3 py-1.5 text-xs text-foreground"
          >
            <span>{{ t("common.draftRestored") }}</span>
            <button type="button" data-testid="draft-discard" class="font-medium underline underline-offset-2" @click="discardDescriptionDraft">
              {{ t("common.discardDraft") }}
            </button>
          </div>
          <UiTextarea
            :id="descriptionId"
            v-model="descriptionDraft"
            :rows="4"
            :placeholder="t('tasks.descriptionPlaceholder')"
            :readonly="!canManage"
            @blur="saveDescription"
          />
        </section>

        <TaskSubtaskList
          v-if="!task.parent_id"
          :charity-id="charityId"
          :task="task"
          :can-manage="canManage"
          @changed="reloadInPlace()"
          @open-task="emit('open-task', $event)"
        />

        <TaskAttachmentList :charity-id="charityId" :task="task" :can-manage="canManage" @updated="applyUpdate" />

        <section>
          <h3 class="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">{{ t("tasks.comments") }}</h3>
          <TaskComments :charity-id="charityId" :task="task" @updated="applyUpdate" />
        </section>

        <section>
          <h3 class="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">{{ t("tasks.activityTitle") }}</h3>
          <TaskActivityLog :activity="task.activity" />
        </section>
      </div>
    </template>
  </UiDrawer>
</template>
