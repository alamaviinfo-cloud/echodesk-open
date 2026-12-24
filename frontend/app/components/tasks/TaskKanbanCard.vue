<script setup lang="ts">
import { MessageSquare } from "lucide-vue-next";
import type { TaskListItem } from "~/types";
import { canCompleteTask, labelColorClass, PRIORITY_CLASSES } from "~/utils/taskUi";
import AssigneeStack from "./AssigneeStack.vue";
import TaskCompleteToggle from "./TaskCompleteToggle.vue";
import TaskDueChip from "./TaskDueChip.vue";
import TaskMoveMenu from "./TaskMoveMenu.vue";

// A kanban card. The title button covers the card (click/Enter opens it);
// the checkbox and the move menu sit above it.
const props = defineProps<{
  task: TaskListItem;
  canManage: boolean;
  popping: boolean;
  dragging: boolean;
  dropBefore: boolean;
  moveTargets: Array<{ id: string | null; name: string }>;
}>();

const emit = defineEmits<{
  open: [];
  "toggle-complete": [event: MouseEvent];
  move: [sectionId: string | null];
}>();

const { t } = useI18n();
const charity = useCharity();
const canComplete = computed(() => canCompleteTask(props.task, charity.permissions.value?.membership_id, props.canManage));
</script>

<template>
  <article
    data-testid="kanban-card"
    class="group relative rounded-lg border bg-white p-3 shadow-sm transition-colors duration-150 hover:border-primary-300 focus-within:border-primary-300"
    :class="[
      dragging ? 'border-dashed border-slate-300 opacity-40' : 'border-slate-200',
      dropBefore ? 'before:absolute before:-top-[5px] before:inset-x-0 before:h-0.5 before:rounded-full before:bg-primary-500' : '',
    ]"
    :draggable="canManage"
  >
    <div class="flex items-start gap-2">
      <TaskCompleteToggle
        class="mt-0.5"
        size="sm"
        :completed="task.is_completed"
        :title="task.title"
        :pop="popping"
        :disabled="!canComplete"
        :disabled-reason="t('tasks.completeNotAllowed')"
        @toggle="emit('toggle-complete', $event)"
      />
      <button
        type="button"
        data-testid="kanban-open"
        class="flex-1 rounded text-left text-sm leading-snug after:absolute after:inset-0 after:rounded-lg after:content-[''] focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring"
        :class="task.is_completed ? 'text-slate-500 line-through' : ''"
        @click="emit('open')"
      >
        {{ task.title }}
      </button>
      <TaskMoveMenu
        v-if="canManage && moveTargets.length > 1"
        class="relative z-10 -mr-1.5 -mt-1.5 opacity-0 transition-opacity duration-150 focus-within:opacity-100 group-focus-within:opacity-100 group-hover:opacity-100 [@media(hover:none)]:opacity-100"
        :task-title="task.title"
        :current-section-id="task.section_id"
        :targets="moveTargets"
        @move="emit('move', $event)"
      />
    </div>

    <div v-if="task.labels.length || task.priority !== 'normal'" class="mt-2 flex flex-wrap gap-1">
      <span v-for="label in task.labels" :key="label.id" class="rounded-md px-2 py-0.5 text-[11px] font-medium" :class="labelColorClass(label.color)">
        {{ label.name }}
      </span>
      <span v-if="task.priority !== 'normal'" class="rounded-md px-2 py-0.5 text-[11px] font-semibold" :class="PRIORITY_CLASSES[task.priority]">
        {{ t(`tasks.priority.${task.priority}`) }}
      </span>
    </div>

    <div class="mt-2 flex items-center gap-2 text-[11px] text-slate-600">
      <span v-if="task.subtask_count" :title="t('tasks.subtasks')">{{ task.subtask_done_count }}/{{ task.subtask_count }}</span>
      <span v-if="task.comment_count" class="inline-flex items-center gap-0.5">
        <MessageSquare class="size-3" aria-hidden="true" />{{ task.comment_count }}
        <span class="sr-only">{{ t("tasks.tab.comments") }}</span>
      </span>
      <span class="flex-1" />
      <TaskDueChip :due-date="task.due_date" :completed="task.is_completed" />
      <AssigneeStack :assignees="task.assignees" :max="3" />
    </div>
  </article>
</template>
