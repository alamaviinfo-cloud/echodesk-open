<script setup lang="ts">
import { CheckCircle2, Copy, CornerDownRight, Trash2 } from "lucide-vue-next";
import type { TaskDetail } from "~/types";

// Top row of the task panel: completion, parent link and the task's actions.
const props = defineProps<{
  task: TaskDetail;
  canManage: boolean;
  /** Only assignees, collaborators and task managers may tick the task off. */
  canComplete: boolean;
  canDelete: boolean;
  /** A background refresh or save is running. */
  busy: boolean;
  completing: boolean;
  duplicating: boolean;
}>();

const emit = defineEmits<{
  "toggle-complete": [event: MouseEvent];
  "open-task": [id: string];
  duplicate: [];
  delete: [];
}>();

const { t } = useI18n();

function onComplete(event: MouseEvent) {
  if (props.canComplete) emit("toggle-complete", event);
}
</script>

<template>
  <div class="flex shrink-0 items-center gap-2 border-b border-slate-100 px-4 py-2">
    <button
      type="button"
      data-autofocus
      data-testid="panel-complete"
      :aria-pressed="task.is_completed"
      :aria-disabled="!canComplete || undefined"
      :title="canComplete ? undefined : t('tasks.completeNotAllowed')"
      :disabled="completing"
      class="inline-flex h-8 items-center gap-1.5 rounded-md border px-2.5 text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
      :class="[
        task.is_completed ? 'border-emerald-500 bg-emerald-50 text-emerald-700' : 'border-slate-200 text-slate-600',
        !canComplete ? 'cursor-not-allowed opacity-60' : task.is_completed ? '' : 'hover:border-emerald-500 hover:text-emerald-700',
      ]"
      @click="onComplete"
    >
      <CheckCircle2 class="size-3.5" aria-hidden="true" />
      {{ task.is_completed ? t("tasks.completed") : t("tasks.markComplete") }}
    </button>
    <span v-if="task.parent_id" class="inline-flex min-w-0 items-center gap-1 text-xs text-slate-500">
      <CornerDownRight class="size-3 shrink-0" aria-hidden="true" />
      <button
        type="button"
        class="truncate rounded hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        :title="t('tasks.openParent')"
        @click="emit('open-task', task.parent_id!)"
      >
        {{ task.parent_title }}
      </button>
    </span>
    <span class="flex-1" />
    <UiSpinner v-if="busy" class="size-4" data-testid="panel-busy" />
    <UiIconButton v-if="canManage" size="sm" :label="t('tasks.duplicate')" :disabled="duplicating" @click="emit('duplicate')">
      <Copy class="size-4" />
    </UiIconButton>
    <UiIconButton v-if="canDelete" size="sm" variant="danger" data-testid="panel-delete" :label="t('tasks.deleteTask')" @click="emit('delete')">
      <Trash2 class="size-4" />
    </UiIconButton>
  </div>
</template>
