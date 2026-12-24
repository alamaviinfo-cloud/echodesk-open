<script setup lang="ts">
import type { TaskBoardListItem } from "~/types";
import { Kanban } from "lucide-vue-next";
import { boardColorClass } from "~/utils/taskUi";

/** A board as a row of `/tasks`: name, open tasks and a progress ring; the row is a link straight to the board. */
const props = defineProps<{ board: TaskBoardListItem }>();
const { t } = useI18n();

const percent = computed(() => {
  const total = props.board.open_count + props.board.done_count;
  return total ? Math.round((props.board.done_count / total) * 100) : 0;
});
// Circumference of the r=9 ring.
const RING = 2 * Math.PI * 9;
</script>

<template>
  <li>
    <NuxtLink
      :to="`/tasks/board/${board.id}`"
      data-testid="board-row"
      class="flex items-center gap-v2-12 px-v2-8 py-v2-12 hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-v2-brand"
      :class="board.is_archived ? 'text-v2-muted' : 'text-v2-text'"
    >
      <span class="grid size-9 shrink-0 place-items-center rounded-v2-md" :class="boardColorClass(board.color)" aria-hidden="true">
        <Kanban class="size-4" />
      </span>
      <span class="min-w-0 flex-1">
        <span class="block truncate text-v2-body font-v2-strong">{{ board.name }}</span>
        <span class="flex flex-wrap gap-x-v2-8 text-v2-body-sm text-v2-muted">
          <span v-if="board.is_archived">{{ t("tasks.archived") }}</span>
        </span>
      </span>
      <span class="shrink-0 text-v2-body-sm tabular-nums text-v2-muted max-sm:hidden">{{ t("tasks.openTasks", { n: board.open_count }, board.open_count) }}</span>
      <span class="flex shrink-0 items-center gap-v2-4 text-v2-body-sm tabular-nums text-v2-muted">
        <svg class="size-6 -rotate-90 rtl:rotate-90 rtl:-scale-x-100" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="3" class="text-v2-border" />
          <circle
            cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" class="text-v2-done"
            :stroke-dasharray="RING" :stroke-dashoffset="RING * (1 - percent / 100)"
          />
        </svg>
        {{ t("tasks.percentDone", { n: percent }) }}
      </span>
    </NuxtLink>
  </li>
</template>
