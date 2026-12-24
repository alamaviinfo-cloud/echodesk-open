<script setup lang="ts">
import { Archive, ArchiveRestore, ArrowLeft, Kanban, MoreHorizontal, Plus, Settings2 } from "lucide-vue-next";
import type { TaskBoardDetail } from "~/types";
import { boardColorClass } from "~/utils/taskUi";
import TaskBoardCamTitle from "~/components/tasks/cam/TaskBoardCamTitle.vue";
import { inject, onUnmounted, watchEffect } from "vue";
import { PAGE_BACK_STATE, SHELL_BACK_KEY, type PageBack } from "~/utils/pageBack";

/**
 * The board header: back, the board's tile, the name renamed in place, archived as a quiet word, one primary "add task",
 * and custom fields and archive behind "⋯".
 */
const props = defineProps<{
  board: TaskBoardDetail | null;
  canManageBoards: boolean;
  canManageTasks: boolean;
  rename: (name: string) => Promise<boolean>;
}>();
const emit = defineEmits<{ "add-task": []; fields: []; archive: [] }>();
const { t } = useI18n();
// As `PageHeader`: on phones the app header's back arrow leads the same way, so the link shows from `lg` only.
const shellBack = inject(SHELL_BACK_KEY, false);
const back = computed<PageBack>(() => ({ to: "/tasks", label: t("tasks.backToBoards") }));
const pageBack = useState<PageBack | null>(PAGE_BACK_STATE, () => null);
let ours: string | null = null;
watchEffect(() => {
  pageBack.value = back.value;
  ours = back.value.to;
});
onUnmounted(() => {
  if (pageBack.value?.to === ours) pageBack.value = null;
});
const hasMenu = computed(() => !!props.board && props.canManageBoards);
</script>

<template>
  <div class="cam-page-header" data-testid="board-cam-header">
    <NuxtLink :to="back.to" class="cam-page-back items-center" :class="shellBack ? 'hidden lg:inline-flex' : 'inline-flex'" data-testid="board-cam-back">
      <ArrowLeft class="cam-page-back-icon size-4" aria-hidden="true" /> {{ back.label }}
    </NuxtLink>
    <div class="cam-page-head">
      <div class="flex min-w-0 items-center gap-3">
        <div v-if="board" class="grid size-10 shrink-0 place-items-center rounded-v2-md" :class="boardColorClass(board.color)" aria-hidden="true">
          <Kanban class="size-5" />
        </div>
        <div class="min-w-0">
          <TaskBoardCamTitle :name="board?.name ?? '…'" :editable="!!board && canManageBoards" :save="rename" />
          <p v-if="board" class="cam-page-meta flex flex-wrap gap-x-v2-8">
            <span v-if="board.is_archived" data-testid="board-cam-archived">{{ t("tasks.archived") }}</span>
            <span v-if="board.description">{{ board.description }}</span>
          </p>
        </div>
      </div>
      <div class="cam-page-actions">
        <UiDropdown v-if="hasMenu" align="right">
          <template #trigger="{ toggle, attrs }">
            <UiIconButton variant="outline" v-bind="attrs" :label="t('common.more')" data-testid="board-cam-more" @click="toggle">
              <MoreHorizontal class="size-4" />
            </UiIconButton>
          </template>
          <UiDropdownItem :icon="Settings2" data-testid="board-cam-fields" @select="emit('fields')">{{ t("tasks.customFields") }}</UiDropdownItem>
          <UiDropdownItem :icon="board?.is_archived ? ArchiveRestore : Archive" data-testid="board-cam-archive" @select="emit('archive')">
            {{ board?.is_archived ? t("tasks.unarchive") : t("tasks.archive") }}
          </UiDropdownItem>
        </UiDropdown>
        <UiButton v-if="board && canManageTasks" data-testid="board-cam-add" @click="emit('add-task')">
          <Plus class="size-4" aria-hidden="true" /> {{ t("tasks.addTask") }}
        </UiButton>
      </div>
    </div>
  </div>
</template>
