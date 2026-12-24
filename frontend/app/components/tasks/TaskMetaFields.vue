<script setup lang="ts">
import { useId } from "vue";
import { Repeat } from "lucide-vue-next";
import type { TaskBoardDetail, TaskDetail, TaskLabel, TaskPriority, TaskRecurrence } from "~/types";
import { isOverdue, PRIORITY_CLASSES } from "~/utils/taskUi";
import AssigneePicker from "./AssigneePicker.vue";
import TaskLabelField from "./TaskLabelField.vue";

// Assignees, dates, priority, recurrence, section, labels and the board's custom fields.
const props = defineProps<{
  charityId: string;
  task: TaskDetail;
  board?: TaskBoardDetail | null;
  canManage: boolean;
  labels: TaskLabel[];
}>();

const emit = defineEmits<{
  patch: [data: Record<string, unknown>];
  "add-assignee": [payload: { type: "member" | "volunteer"; id: string }];
  "remove-assignee": [payload: { type: "member" | "volunteer"; id: string }];
  "label-created": [label: TaskLabel];
}>();

const { t } = useI18n();
const ids = { assignees: useId(), due: useId(), priority: useId(), recurrence: useId(), section: useId(), labels: useId() };

const PRIORITIES: TaskPriority[] = ["low", "normal", "high", "urgent"];
const RECURRENCES: TaskRecurrence[] = ["none", "daily", "weekly", "monthly"];

const showSection = computed(() => !!props.board && !props.task.parent_id);

// `change` (not `input`): one PATCH per chosen date instead of one per keystroke.
function onDueChange(event: Event) {
  const value = (event.target as HTMLInputElement).value || null;
  if (value !== props.task.due_date) emit("patch", { due_date: value });
}

const localCustom = ref<Record<string, unknown>>({ ...(props.task.custom_values ?? {}) });
watch(
  () => [props.task.id, props.task.custom_values] as const,
  () => {
    localCustom.value = { ...(props.task.custom_values ?? {}) };
  },
  { deep: true },
);

function customValue(fieldId: string): string {
  const value = localCustom.value[fieldId];
  return value === null || value === undefined ? "" : String(value);
}

function setCustom(fieldId: string, raw: string) {
  const value = raw || null;
  if ((value ?? "") === customValue(fieldId)) return;
  const next = { ...localCustom.value, [fieldId]: value };
  localCustom.value = next;
  emit("patch", { custom_values: next });
}
</script>

<template>
  <div class="space-y-3">
    <div class="grid grid-cols-[110px_1fr] items-center gap-x-3 gap-y-3 text-sm">
      <span :id="ids.assignees" class="self-start pt-1 text-muted-foreground">{{ t("tasks.assignees") }}</span>
      <AssigneePicker
        :charity-id="charityId"
        :assignees="task.assignees"
        :disabled="!canManage"
        :aria-labelledby="ids.assignees"
        @add="emit('add-assignee', $event)"
        @remove="emit('remove-assignee', $event)"
      />

      <label :for="ids.due" class="text-muted-foreground">{{ t("tasks.dueDate") }}</label>
      <UiInput
        :id="ids.due"
        type="date"
        data-testid="due-date-input"
        :model-value="task.due_date ?? ''"
        class="h-9"
        :class="isOverdue(task.due_date, task.is_completed) ? 'text-rose-700' : ''"
        :disabled="!canManage"
        @change="onDueChange"
      />

      <span :id="ids.priority" class="text-muted-foreground">{{ t("tasks.priorityLabel") }}</span>
      <div role="group" :aria-labelledby="ids.priority" class="flex flex-wrap gap-1">
        <button
          v-for="p in PRIORITIES"
          :key="p"
          type="button"
          :aria-pressed="task.priority === p"
          class="rounded-md px-2 py-1 text-[11px] font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
          :class="task.priority === p ? PRIORITY_CLASSES[p] + ' ring-1 ring-current' : 'bg-slate-50 text-slate-600 hover:bg-slate-100'"
          :disabled="!canManage"
          @click="task.priority !== p && emit('patch', { priority: p })"
        >
          {{ t(`tasks.priority.${p}`) }}
        </button>
      </div>

      <label :for="ids.recurrence" class="text-muted-foreground">{{ t("tasks.recurrenceLabel") }}</label>
      <div class="flex items-center gap-1.5">
        <Repeat class="size-3.5 shrink-0 text-slate-500" aria-hidden="true" />
        <select
          :id="ids.recurrence"
          class="ui-select ui-select-sm"
          :value="task.recurrence"
          :disabled="!canManage"
          @change="emit('patch', { recurrence: ($event.target as HTMLSelectElement).value })"
        >
          <option v-for="r in RECURRENCES" :key="r" :value="r">{{ t(`tasks.recurrence.${r}`) }}</option>
        </select>
      </div>

      <template v-if="showSection">
        <label :for="ids.section" class="text-muted-foreground">{{ t("tasks.section") }}</label>
        <select
          :id="ids.section"
          class="ui-select ui-select-sm"
          :value="task.section_id ?? ''"
          :disabled="!canManage"
          @change="emit('patch', { section_id: ($event.target as HTMLSelectElement).value || null })"
        >
          <option value="">{{ t("tasks.noSection") }}</option>
          <option v-for="s in board?.sections ?? []" :key="s.id" :value="s.id">{{ s.name }}</option>
        </select>
      </template>

      <span :id="ids.labels" class="self-start pt-1 text-muted-foreground">{{ t("tasks.labels") }}</span>
      <TaskLabelField
        role="group"
        :aria-labelledby="ids.labels"
        :charity-id="charityId"
        :selected="task.labels"
        :available="labels"
        :can-manage="canManage"
        @change="(labelIds) => emit('patch', { label_ids: labelIds })"
        @created="emit('label-created', $event)"
      />
    </div>

    <div v-if="board?.custom_fields?.length" class="grid grid-cols-[110px_1fr] items-center gap-x-3 gap-y-3 text-sm">
      <template v-for="field in board.custom_fields" :key="field.id">
        <label :for="`cf-${field.id}`" class="truncate text-muted-foreground" :title="field.name">{{ field.name }}</label>
        <select
          v-if="field.field_type === 'select'"
          :id="`cf-${field.id}`"
          class="ui-select ui-select-sm"
          :value="customValue(field.id)"
          :disabled="!canManage"
          @change="setCustom(field.id, ($event.target as HTMLSelectElement).value)"
        >
          <option value="">—</option>
          <option v-for="opt in field.options" :key="opt" :value="opt">{{ opt }}</option>
        </select>
        <UiInput
          v-else
          :id="`cf-${field.id}`"
          :type="field.field_type === 'number' ? 'number' : field.field_type === 'date' ? 'date' : 'text'"
          :model-value="customValue(field.id)"
          class="h-9"
          :disabled="!canManage"
          @change="setCustom(field.id, ($event.target as HTMLInputElement).value)"
        />
      </template>
    </div>
  </div>
</template>
