<script setup lang="ts">
import { nextTick } from "vue";
import { ChevronDown, GripVertical, Plus, Trash2 } from "lucide-vue-next";
import type { TaskListItem } from "~/types";
import type { SectionGroup } from "~/utils/taskUi";
import TaskListRow from "./TaskListRow.vue";
import { useCamFlip } from "~/composables/useCamFlip";

// List view: sections with task rows, drag-and-drop ordering and quick add. Rows slide to their new places; a row
// that leaves fades out where it stood and a new one lands (`useCamFlip`).
const props = defineProps<{
  groups: SectionGroup[];
  canManage: boolean;
  selectMode: boolean;
  selected: Set<string>;
  poppingId: string | null;
}>();

const emit = defineEmits<{
  "open-task": [id: string];
  "toggle-complete": [task: TaskListItem, event: MouseEvent];
  "toggle-select": [id: string];
  /** Put a task into a section, before `beforeId` (null = at the end). */
  "place-task": [taskId: string, sectionId: string | null, beforeId: string | null];
  "reorder-sections": [ids: string[]];
  "remove-section": [id: string];
  "quick-add": [sectionId: string | null, title: string];
}>();

const { t } = useI18n();
const root = ref<HTMLElement | null>(null);
useCamFlip(() => root.value, "[data-task-row]");

const keyOf = (id: string | null) => id ?? "none";
const collapsed = reactive<Record<string, boolean>>({});
const quickAdd = reactive<Record<string, string>>({});
const quickAddOpen = reactive<Record<string, boolean>>({});
const quickInputs: Record<string, HTMLInputElement | null> = {};

// ── Task drag-and-drop ──
const dragTaskId = ref<string | null>(null);
const dropTarget = ref<{ section: string; beforeId: string | null } | null>(null);
// ── Section drag-and-drop ──
const dragSectionId = ref<string | null>(null);
const dropSectionId = ref<string | null>(null);

function clearDrag() {
  dragTaskId.value = null;
  dropTarget.value = null;
  dragSectionId.value = null;
  dropSectionId.value = null;
}

function onTaskDragStart(task: TaskListItem, event: DragEvent) {
  dragTaskId.value = task.id;
  event.dataTransfer?.setData("application/x-task-id", task.id);
  if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
}

// Pointer in the lower half of a row means "after it".
function onRowDragOver(group: SectionGroup, index: number, event: DragEvent) {
  if (!dragTaskId.value) return; // files and other foreign drags are not ours
  event.preventDefault();
  event.stopPropagation();
  const row = event.currentTarget as HTMLElement;
  const rect = row.getBoundingClientRect();
  const after = event.clientY > rect.top + rect.height / 2;
  const target = after ? group.tasks[index + 1] : group.tasks[index];
  dropTarget.value = { section: keyOf(group.id), beforeId: target?.id ?? null };
}

function onSectionDragOver(group: SectionGroup, event: DragEvent) {
  if (dragTaskId.value) {
    event.preventDefault();
    if (dropTarget.value?.section !== keyOf(group.id)) dropTarget.value = { section: keyOf(group.id), beforeId: null };
  } else if (dragSectionId.value && group.id) {
    event.preventDefault();
    dropSectionId.value = group.id;
  }
}

function onSectionDrop(group: SectionGroup, event: DragEvent) {
  event.preventDefault();
  if (dragTaskId.value) dropTask(group);
  else if (dragSectionId.value && group.id) dropSection(group.id);
  clearDrag();
}

function dropTask(group: SectionGroup) {
  const taskId = dragTaskId.value!;
  const beforeId = dropTarget.value?.section === keyOf(group.id) ? dropTarget.value.beforeId : null;
  const index = group.tasks.findIndex((x) => x.id === taskId);
  // Dropping a row right where it already is changes nothing.
  if (index !== -1 && (beforeId === taskId || beforeId === (group.tasks[index + 1]?.id ?? null))) return;
  emit("place-task", taskId, group.id, beforeId);
}

function dropSection(targetId: string) {
  const dragged = dragSectionId.value;
  if (!dragged || dragged === targetId) return;
  const ids = props.groups.flatMap((g) => (g.id ? [g.id] : [])).filter((id) => id !== dragged);
  const index = ids.indexOf(targetId);
  ids.splice(index === -1 ? ids.length : index, 0, dragged);
  emit("reorder-sections", ids);
}

function onSectionDragStart(sectionId: string, event: DragEvent) {
  dragSectionId.value = sectionId;
  event.dataTransfer?.setData("application/x-task-section", sectionId);
  if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
}

const isDropBefore = (group: SectionGroup, taskId: string) =>
  !!dragTaskId.value && dropTarget.value?.section === keyOf(group.id) && dropTarget.value.beforeId === taskId;
const isDropAtEnd = (group: SectionGroup) =>
  !!dragTaskId.value && dropTarget.value?.section === keyOf(group.id) && dropTarget.value.beforeId === null;

// ── Quick add ──
async function openQuickAdd(group: SectionGroup) {
  quickAddOpen[keyOf(group.id)] = true;
  await nextTick();
  quickInputs[keyOf(group.id)]?.focus();
}

function submitQuickAdd(group: SectionGroup) {
  const key = keyOf(group.id);
  const title = (quickAdd[key] ?? "").trim();
  if (!title) return;
  quickAdd[key] = "";
  emit("quick-add", group.id, title);
}
</script>

<template>
  <div ref="root" class="space-y-5" data-testid="task-list-view">
    <section
      v-for="group in groups"
      :key="keyOf(group.id)"
      data-testid="task-section"
      class="rounded-lg transition-colors duration-150"
      :class="dropTarget?.section === keyOf(group.id) ? 'bg-primary-50/40 ring-1 ring-primary-200' : ''"
      :aria-label="group.id ? group.name : t('tasks.noSection')"
      @dragover="onSectionDragOver(group, $event)"
      @drop="onSectionDrop(group, $event)"
    >
      <div
        v-if="group.id || groups.length > 1"
        class="group/section relative mb-1.5 flex items-center gap-1.5"
        :class="dropSectionId === group.id && dragSectionId ? 'before:absolute before:-top-1 before:inset-x-0 before:h-0.5 before:rounded-full before:bg-primary-500' : ''"
        :draggable="canManage && !!group.id && !selectMode"
        @dragstart="group.id && onSectionDragStart(group.id, $event)"
        @dragend="clearDrag"
      >
        <GripVertical
          v-if="canManage && group.id && !selectMode"
          class="size-3.5 shrink-0 cursor-grab text-slate-400 opacity-0 transition-opacity duration-150 group-focus-within/section:opacity-100 group-hover/section:opacity-100 [@media(hover:none)]:opacity-100"
          aria-hidden="true"
        />
        <!-- "No section" can't be dragged; keep its chevron in line with the other headers. -->
        <span v-else-if="canManage && !selectMode" class="size-3.5 shrink-0" aria-hidden="true" />
        <button
          type="button"
          class="flex items-center gap-1.5 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :aria-expanded="!collapsed[keyOf(group.id)]"
          :aria-controls="`section-${keyOf(group.id)}`"
          @click="collapsed[keyOf(group.id)] = !collapsed[keyOf(group.id)]"
        >
          <ChevronDown class="size-4 text-slate-500 transition-transform duration-200" :class="collapsed[keyOf(group.id)] ? '-rotate-90' : ''" aria-hidden="true" />
          <h3 class="text-sm font-semibold">{{ group.name }}</h3>
          <span class="text-xs text-slate-500">({{ group.tasks.length }})</span>
        </button>
        <UiIconButton
          v-if="canManage && group.id"
          size="sm"
          variant="danger"
          class="ml-1 opacity-0 transition-opacity duration-150 focus-visible:opacity-100 group-focus-within/section:opacity-100 group-hover/section:opacity-100 [@media(hover:none)]:opacity-100"
          :label="t('tasks.deleteSectionNamed', { name: group.name })"
          @click="emit('remove-section', group.id)"
        >
          <Trash2 class="size-3.5" />
        </UiIconButton>
      </div>

      <div v-show="!collapsed[keyOf(group.id)]" :id="`section-${keyOf(group.id)}`">
        <div class="relative">
          <TaskListRow
            v-for="(task, index) in group.tasks"
            :key="task.id"
            :task="task"
            :can-manage="canManage"
            :select-mode="selectMode"
            :selected="selected.has(task.id)"
            :popping="poppingId === task.id"
            :dragging="dragTaskId === task.id"
            :drop-before="isDropBefore(group, task.id)"
            @dragstart="onTaskDragStart(task, $event)"
            @dragend="clearDrag"
            @dragover="onRowDragOver(group, index, $event)"
            @open="emit('open-task', task.id)"
            @toggle-complete="(e: MouseEvent) => emit('toggle-complete', task, e)"
            @toggle-select="emit('toggle-select', task.id)"
          />
        </div>
        <div v-if="isDropAtEnd(group)" class="mx-1 my-1 h-0.5 rounded-full bg-primary-500" data-testid="drop-indicator" aria-hidden="true" />

        <div v-if="canManage" class="mt-0.5 pl-7 pr-2">
          <button
            v-if="!quickAddOpen[keyOf(group.id)]"
            type="button"
            class="flex items-center gap-1.5 rounded py-1 text-xs text-slate-600 transition-colors hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            @click="openQuickAdd(group)"
          >
            <Plus class="size-3.5" aria-hidden="true" /> {{ t("tasks.addTask") }}
          </button>
          <form v-else class="flex gap-2 py-1" @submit.prevent="submitQuickAdd(group)">
            <input
              :ref="(el) => (quickInputs[keyOf(group.id)] = el as HTMLInputElement | null)"
              v-model="quickAdd[keyOf(group.id)]"
              data-testid="quick-add-input"
              :placeholder="t('tasks.taskTitlePlaceholder')"
              :aria-label="t('tasks.taskTitlePlaceholder')"
              class="h-8 w-full rounded-lg border border-input bg-background px-3 text-sm focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-200"
              @keydown.esc.stop="quickAddOpen[keyOf(group.id)] = false"
            />
            <UiButton type="submit" size="sm" :disabled="!(quickAdd[keyOf(group.id)] ?? '').trim()">{{ t("common.add") }}</UiButton>
          </form>
        </div>
      </div>
    </section>
  </div>
</template>
