<script setup lang="ts">
import { AlertTriangle } from "lucide-vue-next";
import type { MyTaskItem } from "~/types";
import type { MyTaskGroup } from "~/utils/myTasks";
import MyTaskRow from "~/components/tasks/MyTaskRow.vue";

/**
 * A group of the glass design's "Assigned to me" flat on the sheet: the late group says so with the triangle
 * and the word (the counts are on the day filter above, once), and a task ticked off folds where it stands, struck through, with "Done" with "Undo" (no confetti).
 */
defineProps<{ group: MyTaskGroup; folded: ReadonlySet<string>; canSnooze: boolean }>();
const emit = defineEmits<{ toggle: [task: MyTaskItem, origin: MouseEvent | Element]; undo: [task: MyTaskItem]; snooze: [task: MyTaskItem]; open: [id: string] }>();
const { t } = useI18n();
</script>

<template>
  <section :aria-labelledby="`cam-group-${group.key}`" data-testid="my-task-cam-group">
    <h2
      :id="`cam-group-${group.key}`"
      class="mb-v2-8 flex items-center gap-v2-4 text-v2-body-sm font-v2-strong"
      :class="group.key === 'overdue' ? 'text-v2-problem' : 'text-v2-muted'"
    >
      <AlertTriangle v-if="group.key === 'overdue'" class="size-4" aria-hidden="true" />
      {{ t(`tasks.group.${group.key}`) }}
    </h2>
    <ul class="divide-y divide-v2-border border-y border-v2-border">
      <template v-for="task in group.tasks" :key="task.id">
        <li v-if="folded.has(task.id)" class="flex items-center gap-v2-8 px-v2-16 py-v2-12 text-v2-body-sm text-v2-muted" data-testid="my-task-folded">
          <svg class="cam-tick size-4 shrink-0 text-v2-done" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path pathLength="1" d="M4 12.5 9.5 18 20 6.5" /></svg>
          <span class="min-w-0 flex-1 truncate" role="status"><s>{{ task.title }}</s> · {{ t("tasks.cam.done") }}</span>
          <UiButton variant="link" size="sm" data-testid="my-task-undo" @click="emit('undo', task)">{{ t("common.undo") }}</UiButton>
        </li>
        <MyTaskRow
          v-else
          :task="task"
          :can-snooze="canSnooze"
          @toggle="(origin: MouseEvent | Element) => emit('toggle', task, origin)"
          @snooze="emit('snooze', task)"
          @open="emit('open', task.id)"
        />
      </template>
    </ul>
  </section>
</template>
