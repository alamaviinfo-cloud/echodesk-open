<script setup lang="ts">
import { computed, ref } from "vue";
import { CheckCircle2, ListPlus, PartyPopper, UserCheck } from "lucide-vue-next";
import type { MyTaskItem, TaskDetail } from "~/types";
import { MY_TASK_FILTERS, type MyTaskFilter, type MyTaskGroup } from "~/utils/myTasks";
import MyTasksCamGroup from "~/components/tasks/cam/MyTasksCamGroup.vue";
import TaskNowLine from "~/components/tasks/cam/TaskNowLine.vue";
import TaskSentenceAdd from "~/components/tasks/cam/TaskSentenceAdd.vue";
import UiCamGlide from "~/components/ui/CamGlide.vue";
import UiStatusRing from "~/components/ui/StatusRing.vue";
import { useCamFlip } from "~/composables/useCamFlip";

/**
 * `/tasks/me` in the glass design: one primary "Add task", the open count as the
 * description, the day filter as one segmented control with a gliding thumb (the late count is said there once, with
 * the problem ring: no badge above it, no number in the group titles), "Show completed" as a chip, the groups
 * flat on the sheet. A ticked row folds where it stands and
 * a filter regroups the list: the rows and group titles that stay slide to their new places (`useCamFlip`).
 */
const props = defineProps<{
  charityId?: string | null;
  groups: MyTaskGroup[];
  visibleGroups: MyTaskGroup[];
  counts: Record<MyTaskFilter, number>;
  openCount: number;
  loaded: boolean;
  loading: boolean;
  loadFailed: boolean;
  canManage: boolean;
  folded: ReadonlySet<string>;
}>();
const filter = defineModel<MyTaskFilter>("filter", { required: true });
const includeCompleted = defineModel<boolean>("includeCompleted", { required: true });
const emit = defineEmits<{
  toggle: [task: MyTaskItem, origin: MouseEvent | Element]; undo: [task: MyTaskItem]; snooze: [task: MyTaskItem];
  open: [id: string]; create: []; retry: []; added: [task: TaskDetail];
}>();
const { t } = useI18n();
// "All" has no number: the header already says how many are open.
const COUNTED: MyTaskFilter[] = ["overdue", "today", "week"];
// Every tick changes the open count, so this layout re-renders with the row that folded.
const groupsEl = ref<HTMLElement | null>(null);
useCamFlip(() => groupsEl.value, "li, h2");
// "Now" goes where the late tasks end: before the first group that is not late, or after the last late one.
const nowAt = computed(() => {
  const at = props.visibleGroups.findIndex((group) => group.key !== "overdue");
  return at < 0 ? props.visibleGroups.length : at;
});
</script>

<template>
  <div class="w-full" data-testid="my-tasks-cam">
    <PageHeader :title="t('tasks.title')" :description="loaded ? t('tasks.myTasksSubtitle', { n: openCount }, openCount) : undefined" :icon="UserCheck">
      <template v-if="canManage" #actions>
        <UiButton data-testid="my-task-new" @click="emit('create')">
          <ListPlus class="size-4" aria-hidden="true" /> {{ t("daily.tasks.new") }}
        </UiButton>
      </template>
    </PageHeader>
    <TasksViewSwitch current="mine" />

    <UiSkeletonList v-if="!loaded && !loadFailed" :rows="6" />
    <UiErrorState v-else-if="!loaded" :retrying="loading" @retry="emit('retry')" />
    <template v-else>
      <TaskSentenceAdd v-if="canManage && charityId" :key="charityId" :charity-id="charityId" class="mb-v2-16" @created="(task: TaskDetail) => emit('added', task)" />
      <EmptyState v-if="groups.length === 0" :icon="PartyPopper" :title="t('tasks.myTasksEmpty')" :description="t('tasks.myTasksEmptyHint')" />
    </template>
    <template v-if="loaded && groups.length">
      <div class="mb-v2-16 flex flex-wrap items-center justify-between gap-v2-8">
        <div class="cam-segmented inline-flex flex-wrap items-center" role="group" :aria-label="t('daily.tasks.filterLabel')" data-testid="my-task-filters">
          <button
            v-for="key in MY_TASK_FILTERS"
            :key="key"
            type="button"
            class="cam-segment cam-segment--filter cam-segment--glide inline-flex items-center whitespace-nowrap"
            :aria-pressed="filter === key"
            :data-testid="`my-task-filter-${key}`"
            @click="filter = key"
          >
            <UiCamGlide v-if="filter === key" group="my-task-filter" easing="--cam-ease-spring-firm" class="cam-segment-thumb" />
            <UiStatusRing v-if="key === 'overdue' && counts.overdue" family="problem" data-testid="overdue-ring" />
            {{ t(`daily.tasks.filters.${key}`) }}
            <span v-if="counts[key] && COUNTED.includes(key)" class="tabular-nums" :class="key === 'overdue' ? 'text-v2-problem' : 'text-v2-muted'" :data-testid="`my-task-count-${key}`">{{ counts[key] }}</span>
          </button>
        </div>
        <button
          type="button"
          class="cam-chip inline-flex items-center gap-v2-4 whitespace-nowrap"
          :aria-pressed="includeCompleted"
          data-testid="include-completed"
          @click="includeCompleted = !includeCompleted"
        >
          <CheckCircle2 class="size-4" aria-hidden="true" /> {{ t("tasks.showCompleted") }}
        </button>
      </div>

      <EmptyState v-if="visibleGroups.length === 0" variant="filtered" :icon="PartyPopper" :title="t(`daily.tasks.filterEmpty.${filter}`)" @clear="filter = 'all'" />
      <div v-else ref="groupsEl" class="space-y-v2-24 transition-opacity duration-150" :class="loading ? 'opacity-60' : ''" :aria-busy="loading || undefined" data-testid="my-task-groups">
        <template v-for="(group, index) in visibleGroups" :key="group.key">
          <TaskNowLine v-if="index === nowAt" />
          <MyTasksCamGroup
            :group="group"
            :folded="folded"
            :can-snooze="canManage"
            @toggle="(task: MyTaskItem, origin: MouseEvent | Element) => emit('toggle', task, origin)"
            @undo="(task: MyTaskItem) => emit('undo', task)"
            @snooze="(task: MyTaskItem) => emit('snooze', task)"
            @open="(id: string) => emit('open', id)"
          />
        </template>
        <TaskNowLine v-if="nowAt === visibleGroups.length" />
      </div>
    </template>
  </div>
</template>
