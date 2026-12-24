<script setup lang="ts">
import { Check, CircleCheck } from "lucide-vue-next";
import type { MyTaskItem } from "~/types";
import { daysBetween, todayIso } from "~/utils/date";

/**
 * One task of the home queue: how late or close it is as a status ring with its word, the title (a link to the task)
 * and its board. The ring at the start of the row finishes it in place; a finished row folds into one line with "Undo".
 */
const props = defineProps<{ task: MyTaskItem; done: boolean }>();
const emit = defineEmits<{ complete: []; undo: [] }>();

const { t } = useI18n();
const fmt = useFormat();
const late = computed(() => !!props.task.due_date && props.task.due_date < todayIso());
const word = computed(() => {
  const due = props.task.due_date;
  if (!due) return t("home.cam.waiting");
  if (late.value) return t("home.waiting.daysLate", { days: daysBetween(due, todayIso()) }, daysBetween(due, todayIso()));
  return due === todayIso() ? t("home.waiting.dueToday") : fmt.date(due);
});
</script>

<template>
  <li
    class="grid grid-cols-[1.75rem_minmax(0,1fr)_auto] items-start gap-x-v2-12 py-3.5"
    data-testid="home-queue-row"
    :data-done="done ? 'true' : undefined"
  >
    <template v-if="done">
      <CircleCheck class="mt-0.5 size-5 text-v2-done" aria-hidden="true" />
      <p class="min-w-0 truncate text-v2-body text-v2-text" role="status">{{ t("home.cam.doneRow", { title: task.title }) }}</p>
      <UiButton variant="ghost" size="sm" class="-my-1" data-testid="home-queue-undo" @click="emit('undo')">{{ t("common.undo") }}</UiButton>
    </template>
    <template v-else>
      <button
        type="button"
        class="cam-done-ring mt-px"
        :aria-label="t('home.cam.completeNamed', { title: task.title })"
        :title="t('home.cam.complete')"
        data-testid="home-queue-complete"
        @click="emit('complete')"
      >
        <Check class="size-3.5" aria-hidden="true" />
      </button>
      <div class="col-span-2 min-w-0">
        <NuxtLink
          :to="`/tasks/me?task=${task.id}`"
          class="block truncate text-v2-body font-medium text-v2-strong hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          data-testid="home-queue-title"
        >
          {{ task.title }}
        </NuxtLink>
        <p class="mt-1 flex min-w-0 flex-wrap items-center gap-x-v2-8 gap-y-v2-4 text-v2-body-sm text-v2-muted">
          <UiStatusBadge :family="late ? 'problem' : 'waiting'" :label="word" />
          <span class="truncate">{{ task.board_name }}</span>
        </p>
      </div>
    </template>
  </li>
</template>
