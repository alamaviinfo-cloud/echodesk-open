<script setup lang="ts">
import { nextTick, useId } from "vue";
import { Plus } from "lucide-vue-next";
import type { TaskListItem } from "~/types";
import type { SectionGroup } from "~/utils/taskUi";
import TaskKanbanCard from "./TaskKanbanCard.vue";
import { camLiftEnd, camLiftStart, camSettleDrop } from "~/utils/camMoments";

// Kanban view: one column per section. Cards can be dragged (with a drop line
// showing where they land) or moved with each card's "Move to section" menu.
const props = defineProps<{
  columns: SectionGroup[];
  /** Every possible destination, including "No section" even when its column is hidden. */
  moveTargets: Array<{ id: string | null; name: string }>;
  canManage: boolean;
  poppingId: string | null;
}>();

const emit = defineEmits<{
  "open-task": [id: string];
  /** Put a task into a section, before `beforeId` (null = at the end). */
  "place-task": [taskId: string, sectionId: string | null, beforeId: string | null];
  "toggle-complete": [task: TaskListItem, event: MouseEvent];
  "quick-add": [sectionId: string | null, title: string];
}>();

const { t } = useI18n();
const idPrefix = useId();
// Columns flat on the sheet in the glass roles, one column per screen on phones (swipe,
// snapping), cards moving on the firm spring.

const keyOf = (id: string | null) => id ?? "none";
const dragTaskId = ref<string | null>(null);
const dropTarget = ref<{ column: string; beforeId: string | null } | null>(null);
const quickAdd = reactive<Record<string, string>>({});
const quickAddOpen = reactive<Record<string, boolean>>({});
const quickInputs: Record<string, HTMLInputElement | null> = {};

// Glass moment: the dragged card lifts, its place dims, and it settles into the new slot.
const board = ref<HTMLElement | null>(null);
const settleId = ref<string | null>(null);
let lifted: Element | null = null;

function clearDrag() {
  dragTaskId.value = null;
  dropTarget.value = null;
  camLiftEnd(lifted);
  lifted = null;
}

/** The dropped card (re-rendered in its new place by the parent's optimistic move) settles from the lift. */
function settle(taskId: string) {
  settleId.value = taskId;
  void nextTick(() => {
    camSettleDrop(board.value?.querySelector(`[data-task-id="${CSS.escape(taskId)}"]`));
    // Kept until the list's enter classes are gone (two frames), so a card from another column never plays both.
    setTimeout(() => {
      if (settleId.value === taskId) settleId.value = null;
    }, 120);
  });
}

function onDragStart(task: TaskListItem, event: DragEvent) {
  dragTaskId.value = task.id;
  lifted = event.currentTarget instanceof Element ? event.currentTarget : null;
  camLiftStart(lifted);
  event.dataTransfer?.setData("application/x-task-id", task.id);
  if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
}

// Only our own card drags are accepted — a file dragged over the board is ignored.
function onCardDragOver(column: SectionGroup, index: number, event: DragEvent) {
  if (!dragTaskId.value) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
  const after = event.clientY > rect.top + rect.height / 2;
  const target = after ? column.tasks[index + 1] : column.tasks[index];
  dropTarget.value = { column: keyOf(column.id), beforeId: target?.id ?? null };
}

function onColumnDragOver(column: SectionGroup, event: DragEvent) {
  if (!dragTaskId.value) return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
  if (dropTarget.value?.column !== keyOf(column.id)) dropTarget.value = { column: keyOf(column.id), beforeId: null };
}

function onColumnDragLeave(column: SectionGroup, event: DragEvent) {
  const related = event.relatedTarget as Node | null;
  if (related && (event.currentTarget as HTMLElement).contains(related)) return;
  if (dropTarget.value?.column === keyOf(column.id)) dropTarget.value = null;
}

function onColumnDrop(column: SectionGroup, event: DragEvent) {
  const taskId = dragTaskId.value;
  if (!taskId) return;
  event.preventDefault();
  const beforeId = dropTarget.value?.column === keyOf(column.id) ? dropTarget.value.beforeId : null;
  clearDrag();
  const index = column.tasks.findIndex((x) => x.id === taskId);
  if (index !== -1 && (beforeId === taskId || beforeId === (column.tasks[index + 1]?.id ?? null))) return;
  settle(taskId);
  emit("place-task", taskId, column.id, beforeId);
}

const isDropBefore = (column: SectionGroup, taskId: string) =>
  !!dragTaskId.value && dropTarget.value?.column === keyOf(column.id) && dropTarget.value.beforeId === taskId;
const isDropAtEnd = (column: SectionGroup) =>
  !!dragTaskId.value && dropTarget.value?.column === keyOf(column.id) && dropTarget.value.beforeId === null;

async function openQuickAdd(column: SectionGroup) {
  quickAddOpen[keyOf(column.id)] = true;
  await nextTick();
  quickInputs[keyOf(column.id)]?.focus();
}

function submitQuickAdd(column: SectionGroup) {
  const key = keyOf(column.id);
  const title = (quickAdd[key] ?? "").trim();
  if (!title) return;
  quickAdd[key] = "";
  emit("quick-add", column.id, title);
}
</script>

<template>
  <div ref="board" class="custom-scrollbar flex items-start gap-4 overflow-x-auto pb-3 max-sm:snap-x max-sm:snap-mandatory" data-testid="kanban">
    <section
      v-for="column in props.columns"
      :key="keyOf(column.id)"
      data-testid="kanban-column"
      :aria-labelledby="`${idPrefix}-${keyOf(column.id)}`"
      class="flex max-h-[calc(100dvh-16rem)] min-h-[9rem] w-72 shrink-0 flex-col rounded-xl border transition-colors duration-150"
      :class="['max-sm:w-full max-sm:snap-start', dropTarget?.column === keyOf(column.id) ? 'border-v2-brand bg-v2-brand-soft' : 'border-v2-border bg-v2-subtle']"
      @dragover="onColumnDragOver(column, $event)"
      @dragleave="onColumnDragLeave(column, $event)"
      @drop="onColumnDrop(column, $event)"
    >
      <header class="flex shrink-0 items-center justify-between px-3 pb-1 pt-3">
        <h3 :id="`${idPrefix}-${keyOf(column.id)}`" class="text-sm font-semibold">{{ column.name }}</h3>
        <span class="text-xs text-slate-600">{{ column.tasks.length }}</span>
      </header>

      <div class="custom-scrollbar min-h-[60px] flex-1 overflow-y-auto px-2 pb-2 pt-1">
        <TransitionGroup name="kanban-card" tag="div" class="relative space-y-2">
          <TaskKanbanCard
            v-for="(task, index) in column.tasks"
            :key="task.id"
            :data-task-id="task.id"
            :data-echo-id="task.id"
            :data-cam-settle="settleId === task.id || undefined"
            :task="task"
            :can-manage="canManage"
            :popping="poppingId === task.id"
            :dragging="dragTaskId === task.id"
            :drop-before="isDropBefore(column, task.id)"
            :move-targets="moveTargets"
            @dragstart="onDragStart(task, $event)"
            @dragend="clearDrag"
            @dragover="onCardDragOver(column, index, $event)"
            @open="emit('open-task', task.id)"
            @toggle-complete="(e: MouseEvent) => emit('toggle-complete', task, e)"
            @move="(sectionId: string | null) => emit('place-task', task.id, sectionId, null)"
          />
        </TransitionGroup>
        <div v-if="isDropAtEnd(column)" class="mt-2 h-10 rounded-lg border-2 border-dashed border-primary-400 bg-primary-50/60" data-testid="drop-indicator" aria-hidden="true" />

        <div v-if="canManage" class="mt-2">
          <button
            v-if="!quickAddOpen[keyOf(column.id)]"
            type="button"
            class="flex w-full items-center gap-1.5 rounded px-1 py-1 text-xs text-slate-600 transition-colors hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            @click="openQuickAdd(column)"
          >
            <Plus class="size-3.5" aria-hidden="true" /> {{ t("tasks.addTask") }}
          </button>
          <form v-else class="space-y-1.5" @submit.prevent="submitQuickAdd(column)">
            <input
              :ref="(el) => (quickInputs[keyOf(column.id)] = el as HTMLInputElement | null)"
              v-model="quickAdd[keyOf(column.id)]"
              :placeholder="t('tasks.taskTitlePlaceholder')"
              :aria-label="t('tasks.taskTitlePlaceholder')"
              class="h-8 w-full rounded-lg border border-input bg-white px-3 text-sm focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-200"
              @keydown.esc.stop="quickAddOpen[keyOf(column.id)] = false"
            />
            <UiButton type="submit" size="sm" class="w-full" :disabled="!(quickAdd[keyOf(column.id)] ?? '').trim()">
              {{ t("common.add") }}
            </UiButton>
          </form>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
/* FLIP: cards glide to their new slot; transform/opacity only. */
.kanban-card-move {
  transition: transform var(--dur-base) var(--ease-move);
}
/* Not `:global(html.cam) .x`: Vue compiles that to a bare `html.cam`. */
html.cam .kanban-card-move {
  transition-timing-function: var(--cam-ease-spring-firm);
}
.kanban-card-enter-active {
  transition: opacity var(--dur-base) var(--ease-out), transform var(--dur-base) var(--ease-out);
}
.kanban-card-leave-active {
  transition: opacity var(--dur-fast) var(--ease-in);
  position: absolute;
  left: 0;
  right: 0;
}
.kanban-card-enter-from {
  opacity: 0;
  transform: scale(0.97);
}
.kanban-card-leave-to {
  opacity: 0;
}
</style>
