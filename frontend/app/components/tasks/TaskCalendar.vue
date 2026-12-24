<script setup lang="ts">
import type { TaskBoardDetail, TaskListItem } from "~/types";
import { addDaysIso, toIsoDate } from "~/utils/date";
import TaskCalendarCam from "./TaskCalendarCam.vue";

const props = defineProps<{
  /** Board context — the default task source. */
  board?: TaskBoardDetail | null;
  hideCompleted: boolean;
}>();

const emit = defineEmits<{
  "open-task": [id: string];
  /** Visible grid range (first/last cell, ISO dates) — emitted on mount and month change. */
  "range-change": [range: { start: string; end: string }];
}>();

const cursor = ref(new Date());
// The month and its tasks in the glass calendar frame.
const camTasks = computed(() => Object.values(tasksByDate.value).flat());

const tasksByDate = computed<Record<string, TaskListItem[]>>(() => {
  const map: Record<string, TaskListItem[]> = {};
  for (const task of props.board?.tasks ?? []) {
    if (task.parent_id || !task.due_date) continue;
    if (props.hideCompleted && task.is_completed) continue;
    (map[task.due_date.slice(0, 10)] ??= []).push(task);
  }
  return map;
});

/** Monday on or before the 1st of the cursor's month. */
function gridStart(c: Date): string {
  const first = new Date(c.getFullYear(), c.getMonth(), 1);
  return addDaysIso(toIsoDate(first), -((first.getDay() + 6) % 7));
}

// Derived from the cursor alone (not `cells`) so task updates never re-trigger fetch loops upstream.
watch(
  cursor,
  (c) => {
    const start = gridStart(c);
    emit("range-change", { start, end: addDaysIso(start, 41) });
  },
  { immediate: true },
);
</script>

<template>
  <TaskCalendarCam v-model:cursor="cursor" :tasks="camTasks" @open-task="(id: string) => emit('open-task', id)" />
</template>
