<script setup lang="ts">
import { GripVertical, MessageSquare, Paperclip } from "lucide-vue-next";
import type { TaskListItem } from "~/types";
import { canCompleteTask, labelColorClass, PRIORITY_CLASSES } from "~/utils/taskUi";
import AssigneeStack from "./AssigneeStack.vue";
import TaskCompleteToggle from "./TaskCompleteToggle.vue";
import TaskDueChip from "./TaskDueChip.vue";

// One task in the list view. The title is a real button stretched over the
// row, so the whole row is clickable and keyboard users can Tab + Enter to it.
const props = defineProps<{
  task: TaskListItem;
  canManage: boolean;
  selectMode: boolean;
  selected: boolean;
  /** Play the completion pop on this row's checkbox. */
  popping: boolean;
  dragging: boolean;
  /** Show the drop line above this row. */
  dropBefore: boolean;
}>();

const emit = defineEmits<{
  open: [];
  "toggle-complete": [event: MouseEvent];
  "toggle-select": [];
}>();

const { t } = useI18n();
const charity = useCharity();
const canComplete = computed(() => canCompleteTask(props.task, charity.permissions.value?.membership_id, props.canManage));

function onActivate() {
  if (props.selectMode) emit("toggle-select");
  else emit("open");
}
</script>

<template>
  <div
    data-testid="task-row"
    data-task-row
    class="group relative flex items-center gap-2 rounded-lg border px-2 py-1.5 transition-colors duration-150"
    :class="[
      dragging ? 'opacity-40' : '',
      selected ? 'border-primary-200 bg-primary-50/60' : 'border-transparent hover:border-slate-200 hover:bg-white focus-within:border-slate-200 focus-within:bg-white',
      dropBefore ? 'before:absolute before:-top-[3px] before:inset-x-1 before:h-0.5 before:rounded-full before:bg-primary-500' : '',
    ]"
    :draggable="canManage && !selectMode"
  >
    <GripVertical
      v-if="canManage && !selectMode"
      class="relative z-10 size-3.5 shrink-0 cursor-grab text-slate-400 opacity-0 transition-opacity duration-150 hover:text-slate-600 group-focus-within:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100"
      aria-hidden="true"
    />
    <input
      v-if="selectMode"
      type="checkbox"
      data-testid="row-select"
      class="relative z-10 shrink-0 rounded border-slate-300"
      :checked="selected"
      :aria-label="t('tasks.selectTask', { title: task.title })"
      @change="emit('toggle-select')"
    />
    <TaskCompleteToggle
      :completed="task.is_completed"
      :title="task.title"
      :pop="popping"
      :disabled="!canComplete"
      :disabled-reason="t('tasks.completeNotAllowed')"
      @toggle="emit('toggle-complete', $event)"
    />

    <button
      type="button"
      data-testid="task-open"
      class="min-w-0 flex-1 truncate rounded text-left text-sm after:absolute after:inset-0 after:rounded-lg after:content-[''] focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring"
      :class="task.is_completed ? 'text-slate-500 line-through' : ''"
      :aria-pressed="selectMode ? selected : undefined"
      @click="onActivate"
    >
      {{ task.title }}
    </button>

    <span
      v-for="label in task.labels"
      :key="label.id"
      class="hidden shrink-0 rounded-md px-2.5 py-1 text-xs font-medium sm:inline-flex"
      :class="labelColorClass(label.color)"
    >
      {{ label.name }}
    </span>
    <span v-if="task.priority !== 'normal'" class="hidden shrink-0 rounded-md px-2.5 py-1 text-xs font-semibold sm:inline-flex" :class="PRIORITY_CLASSES[task.priority]">
      {{ t(`tasks.priority.${task.priority}`) }}
    </span>
    <span v-if="task.subtask_count" class="shrink-0 text-[11px] text-slate-600" :title="t('tasks.subtasks')">
      {{ task.subtask_done_count }}/{{ task.subtask_count }}
    </span>
    <span v-if="task.comment_count" class="inline-flex shrink-0 items-center gap-0.5 text-[11px] text-slate-600">
      <MessageSquare class="size-3" aria-hidden="true" />{{ task.comment_count }}
      <span class="sr-only">{{ t("tasks.tab.comments") }}</span>
    </span>
    <span v-if="task.attachment_count" class="inline-flex shrink-0 items-center gap-0.5 text-[11px] text-slate-600">
      <Paperclip class="size-3" aria-hidden="true" />{{ task.attachment_count }}
      <span class="sr-only">{{ t("tasks.attachments") }}</span>
    </span>
    <TaskDueChip :due-date="task.due_date" :completed="task.is_completed" />
    <!-- Slot sized for 3 avatars so due dates line up in a column (only a "+N" chip widens it). -->
    <div class="flex shrink-0 justify-end sm:min-w-[4.75rem]">
      <AssigneeStack :assignees="task.assignees" :max="3" size="md" />
    </div>
  </div>
</template>
