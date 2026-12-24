<script setup lang="ts">
import { Archive, CheckSquare, Plus } from "lucide-vue-next";
import type { TaskBoardListItem } from "~/types";
import TaskBoardCamRow from "~/components/tasks/cam/TaskBoardCamRow.vue";

/** `/tasks`: one primary "create board", the archived ones behind a chip, the boards as rows on the sheet. */
const props = defineProps<{
  boards: TaskBoardListItem[];
  loading: boolean;
  loadFailed: boolean;
  filtered: boolean;
  canCreate: boolean;
}>();
const archived = defineModel<boolean>("archived", { required: true });
const emit = defineEmits<{ create: []; retry: []; clear: [] }>();
const { t } = useI18n();
const showList = computed(() => props.boards.length > 0);
</script>

<template>
  <div data-testid="tasks-cam">
    <PageHeader :title="t('tasks.title')" :description="t('tasks.subtitle')" :icon="CheckSquare">
      <template #actions>
        <UiButton v-if="canCreate" data-testid="tasks-cam-create" @click="emit('create')">
          <Plus class="size-4" aria-hidden="true" /> {{ t("tasks.createBoard") }}
        </UiButton>
      </template>
    </PageHeader>
    <TasksViewSwitch current="all" />

    <div class="mb-v2-16 flex flex-wrap items-center gap-v2-8">
      <button
        type="button"
        class="cam-chip inline-flex items-center gap-v2-4 whitespace-nowrap"
        :aria-pressed="archived"
        data-testid="tasks-cam-archived"
        @click="archived = !archived"
      >
        <Archive class="size-4" aria-hidden="true" /> {{ t("tasks.showArchived") }}
      </button>
    </div>

    <UiSkeletonList v-if="loading && !showList" :rows="6" />
    <UiErrorState v-else-if="loadFailed && !showList" :retrying="loading" @retry="emit('retry')" />
    <EmptyState v-else-if="!showList && filtered" variant="filtered" :title="t('common.noMatches')" :description="t('common.noMatchesHint')" @clear="emit('clear')" />
    <EmptyState v-else-if="!showList" :icon="CheckSquare" :title="t('tasks.empty')" :description="t('tasks.emptyHint')">
      <template v-if="canCreate" #actions>
        <UiButton @click="emit('create')"><Plus class="size-4" aria-hidden="true" /> {{ t("tasks.createBoard") }}</UiButton>
      </template>
    </EmptyState>
    <ul
      v-else
      class="divide-y divide-v2-border border-y border-v2-border transition-opacity duration-150"
      :class="loading ? 'opacity-60' : ''"
      :aria-busy="loading || undefined"
      data-testid="tasks-cam-list"
    >
      <TaskBoardCamRow v-for="b in boards" :key="b.id" :board="b" />
    </ul>
  </div>
</template>
