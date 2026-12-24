<script setup lang="ts">
import { defineAsyncComponent } from "vue";
import type { TaskBoardDetail, TaskBoardPerson, TaskDetail, TaskListItem, TaskSection } from "~/types";
import {
  BOARD_VIEWS, type BoardView, bySortOrder, canCompleteTask, groupBySection, listFieldsFromDetail, useCheckPop, useTaskQuery,
} from "~/utils/taskUi";
import TaskBoardPeople from "./TaskBoardPeople.vue";
import TaskBoardToolbar from "./TaskBoardToolbar.vue";
import TaskBulkBar from "./TaskBulkBar.vue";
import TaskCalendar from "./TaskCalendar.vue";
import TaskKanban from "./TaskKanban.vue";
import TaskListView from "./TaskListView.vue";

// Loads after the screen shows: the panel and its comments weigh more than the rest of it.
const TaskDetailPanel = defineAsyncComponent(() => import("~/components/tasks/TaskDetailPanel.vue"));

const props = defineProps<{
  charityId: string;
  boardId: string;

}>();

const emit = defineEmits<{ loaded: [board: TaskBoardDetail] }>();

const { t } = useI18n();
const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const { celebrateAt } = useCelebrate();
const { poppingId, pop } = useCheckPop();

const board = ref<TaskBoardDetail | null>(null);
const loading = ref(true);
const loadFailed = ref(false);
const refreshing = ref(false);
const people = ref<TaskBoardPerson[]>([]);
const hideCompleted = ref(false);
const selectMode = ref(false);
const selected = ref<Set<string>>(new Set());
const bulkBusy = ref(false);
const exporting = ref(false);
const showNewSection = ref(false);
const newSectionName = ref("");

// View and open task live in the URL: refresh/share/back keep them, and a data
// refresh never resets them.
const view = useRouteTab<BoardView>("view", "list", BOARD_VIEWS);
const openTaskId = useTaskQuery();

const canManage = computed(() => charity.hasPermission("tasks.manage"));
const base = computed(() => `/charities/${props.charityId}/task-boards/${props.boardId}`);

// Bumped by every optimistic local change: a refresh that started earlier must
// not overwrite it with stale data.
let localEpoch = 0;

watch(
  () => props.boardId,
  () => {
    board.value = null;
    void refresh();
    void loadPeople();
  },
  { immediate: true },
);

/** `background` keeps the board on screen and only shows a small spinner. */
async function refresh({ background = false } = {}) {
  if (!props.boardId) return;
  const epoch = localEpoch;
  if (background) refreshing.value = true;
  else {
    loading.value = true;
    loadFailed.value = false;
  }
  try {
    const fresh = await api.get<TaskBoardDetail>(base.value);
    if (background && epoch !== localEpoch) return;
    board.value = fresh;
    emit("loaded", fresh);
  } catch (err) {
    if (board.value) toast.error(api.resolveError(err));
    else loadFailed.value = true;
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}

async function loadPeople() {
  try {
    people.value = await api.get<TaskBoardPerson[]>(`${base.value}/people`);
  } catch {
    /* the people strip is optional */
  }
}

let peopleTimer: ReturnType<typeof setTimeout> | null = null;
function refreshPeopleSoon() {
  if (peopleTimer) clearTimeout(peopleTimer);
  peopleTimer = setTimeout(loadPeople, 800);
}

defineExpose({ refresh: () => refresh({ background: true }) });

const groups = computed(() => (board.value ? groupBySection(board.value, hideCompleted.value, t("tasks.noSection")) : []));
const moveTargets = computed(() => [
  { id: null, name: t("tasks.noSection") },
  ...(board.value?.sections ?? []).map((s) => ({ id: s.id, name: s.name })),
]);
const topLevel = computed(() => board.value?.tasks.filter((task) => !task.parent_id) ?? []);
const doneCount = computed(() => topLevel.value.filter((task) => task.is_completed).length);

// ── Local state helpers ──

function setFields(taskId: string, fields: Partial<TaskListItem>) {
  const task = board.value?.tasks.find((x) => x.id === taskId);
  if (task) Object.assign(task, fields);
}

/** Replace a row with the server's version of the task (no board refetch). */
function applyDetail(detail: TaskDetail) {
  if (!board.value || detail.board_id !== board.value.id) return;
  localEpoch++;
  const index = board.value.tasks.findIndex((x) => x.id === detail.id);
  if (index === -1 || detail.parent_id) {
    // New row, or a subtask whose parent's counters changed: fetch quietly.
    void refresh({ background: true });
    return;
  }
  board.value.tasks[index] = { ...board.value.tasks[index]!, ...listFieldsFromDetail(detail) };
}

// ── Task actions ──

async function toggleComplete(task: TaskListItem, event: MouseEvent) {
  // The API would refuse it: no optimistic tick (or confetti) to roll back.
  if (!canCompleteTask(task, charity.permissions.value?.membership_id, canManage.value)) return;
  const completed = !task.is_completed;
  localEpoch++;
  setFields(task.id, { is_completed: completed });
  if (completed) {
    pop(task.id);
    celebrateAt(event);
  }
  try {
    const detail = await api.post<TaskDetail>(`/charities/${props.charityId}/tasks/${task.id}/complete`, { completed });
    applyDetail(detail);
    // A recurring task spawns its next occurrence when completed.
    if (completed && detail.recurrence !== "none") void refresh({ background: true });
    refreshPeopleSoon();
  } catch (err) {
    setFields(task.id, { is_completed: !completed });
    toast.error(api.resolveError(err));
  }
}

async function createTask(sectionId: string | null, title: string) {
  try {
    const detail = await api.post<TaskDetail>(`/charities/${props.charityId}/tasks`, {
      board_id: props.boardId,
      section_id: sectionId,
      title,
    });
    localEpoch++;
    board.value?.tasks.push({ ...listFieldsFromDetail(detail), sort_order: 0 });
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

/** Move a task into a section before `beforeId` — at once, rolled back if the server refuses. */
async function placeTask(taskId: string, sectionId: string | null, beforeId: string | null) {
  if (!board.value) return;
  const ids = topLevel.value
    .filter((x) => x.section_id === sectionId && x.id !== taskId)
    .sort(bySortOrder)
    .map((x) => x.id);
  const index = beforeId ? ids.indexOf(beforeId) : -1;
  ids.splice(index === -1 ? ids.length : index, 0, taskId);

  const snapshot = board.value.tasks
    .filter((x) => ids.includes(x.id))
    .map((x) => ({ id: x.id, section_id: x.section_id, sort_order: x.sort_order }));
  localEpoch++;
  ids.forEach((id, order) => setFields(id, { section_id: sectionId, sort_order: order }));
  try {
    await api.post(`${base.value}/reorder-tasks`, { section_id: sectionId, task_ids: ids });
  } catch (err) {
    for (const row of snapshot) setFields(row.id, { section_id: row.section_id, sort_order: row.sort_order });
    toast.error(t("tasks.moveFailed", { reason: api.resolveError(err) }));
  }
}

async function reorderSections(ids: string[]) {
  if (!board.value) return;
  const before = board.value.sections;
  const byId = new Map(before.map((s) => [s.id, s]));
  localEpoch++;
  board.value.sections = ids.flatMap((id) => (byId.has(id) ? [byId.get(id)!] : []));
  try {
    await api.post(`${base.value}/reorder-sections`, { section_ids: ids });
  } catch (err) {
    board.value.sections = before;
    toast.error(api.resolveError(err));
  }
}

async function addSection() {
  const name = newSectionName.value.trim();
  if (!name || !board.value) return;
  try {
    const section = await api.post<TaskSection>(`${base.value}/sections`, { name });
    localEpoch++;
    board.value.sections = [...board.value.sections, section];
    newSectionName.value = "";
    showNewSection.value = false;
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function removeSection(sectionId: string) {
  const subject = board.value?.sections.find((s) => s.id === sectionId)?.name;
  if (!(await dialog.confirm({ message: t("tasks.deleteSectionConfirm"), danger: true, confirmText: t("common.delete"), subject }))) return;
  try {
    await api.delete(`${base.value}/sections/${sectionId}`);
    if (!board.value) return;
    localEpoch++;
    board.value.sections = board.value.sections.filter((s) => s.id !== sectionId);
    for (const task of board.value.tasks) if (task.section_id === sectionId) task.section_id = null;
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

// ── Selection ──

function toggleSelectMode() {
  selectMode.value = !selectMode.value;
  selected.value = new Set();
}

function toggleSelect(taskId: string) {
  const next = new Set(selected.value);
  if (next.has(taskId)) next.delete(taskId);
  else next.add(taskId);
  selected.value = next;
}

async function bulk(action: "complete" | "delete" | "move", sectionId: string | null = null) {
  if (!selected.value.size || bulkBusy.value) return;
  if (action === "delete" && !(await dialog.confirm({ message: t("tasks.bulkDeleteConfirm", { n: selected.value.size }), danger: true, confirmText: t("common.delete") }))) return;
  bulkBusy.value = true;
  try {
    await api.post<{ affected: number }>(`/charities/${props.charityId}/tasks/bulk`, { ids: [...selected.value], action, section_id: sectionId });
    selected.value = new Set();
    selectMode.value = false;
    await refresh({ background: true });
    refreshPeopleSoon();
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    bulkBusy.value = false;
  }
}

// ── Detail panel ──

function onPanelChanged(detail: TaskDetail) {
  applyDetail(detail);
  refreshPeopleSoon();
}

function onPanelDeleted(taskId: string) {
  if (!board.value) return;
  localEpoch++;
  board.value.tasks = board.value.tasks.filter((x) => x.id !== taskId && x.parent_id !== taskId);
  refreshPeopleSoon();
}

// ── Calendar export ──

async function downloadIcs() {
  if (exporting.value) return;
  exporting.value = true;
  try {
    await api.download(`${base.value}/export.ics`, t("tasks.icsFileName", { name: board.value?.name ?? t("tasks.title") }));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    exporting.value = false;
  }
}
</script>

<template>
  <div>
    <UiSkeletonList v-if="loading && !board" :rows="6" data-testid="board-loading" />

    <UiErrorState v-else-if="loadFailed && !board" :retrying="loading" @retry="refresh()" />

    <template v-else-if="board">
      <TaskBoardToolbar
        :view="view"
        :done="doneCount"
        :total="topLevel.length"
        :hide-completed="hideCompleted"
        :select-mode="selectMode"
        :can-manage="canManage"
        :refreshing="refreshing"
        :exporting="exporting"
        @update:view="view = $event"
        @toggle-completed="hideCompleted = !hideCompleted"
        @toggle-select="toggleSelectMode"
        @add-section="showNewSection = !showNewSection"
        @export="downloadIcs"
      />

      <TaskBulkBar
        v-if="selectMode && selected.size"
        :count="selected.size"
        :sections="board.sections"
        :busy="bulkBusy"
        @complete="bulk('complete')"
        @move="(sectionId) => bulk('move', sectionId)"
        @delete="bulk('delete')"
        @clear="selected = new Set()"
      />

      <form v-if="showNewSection" class="mb-4 flex gap-2" @submit.prevent="addSection">
        <UiInput v-model="newSectionName" :placeholder="t('tasks.sectionNamePlaceholder')" :aria-label="t('tasks.sectionNamePlaceholder')" class="max-w-xs" />
        <UiButton type="submit" size="sm" :disabled="!newSectionName.trim()">{{ t("common.add") }}</UiButton>
      </form>

      <TaskBoardPeople v-if="people.length" :people="people" />

      <TaskKanban
        v-if="view === 'kanban'"
        :columns="groups"
        :move-targets="moveTargets"
        :can-manage="canManage"
        :popping-id="poppingId"
        @open-task="(id) => (openTaskId = id)"
        @place-task="placeTask"
        @toggle-complete="toggleComplete"
        @quick-add="createTask"
      />

      <TaskCalendar
        v-else-if="view === 'calendar'"
        :board="board"
        :hide-completed="hideCompleted"
        @open-task="(id) => (openTaskId = id)"
      />

      <TaskListView
        v-else
        :groups="groups"
        :can-manage="canManage"
        :select-mode="selectMode"
        :selected="selected"
        :popping-id="poppingId"
        @open-task="(id) => (openTaskId = id)"
        @toggle-complete="toggleComplete"
        @toggle-select="toggleSelect"
        @place-task="placeTask"
        @reorder-sections="reorderSections"
        @remove-section="removeSection"
        @quick-add="createTask"
      />
    </template>

    <!-- A person's own task opens from its link even when its board is closed to them (404). -->
    <TaskDetailPanel
      v-if="board || (loadFailed && openTaskId)"
      :charity-id="charityId"
      :task-id="openTaskId"
      :board="board"
      @close="openTaskId = null"
      @changed="onPanelChanged"
      @created="refresh({ background: true })"
      @deleted="onPanelDeleted"
      @open-task="(id) => (openTaskId = id)"
    />
  </div>
</template>
