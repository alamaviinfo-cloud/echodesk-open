<script setup lang="ts">
import { CalendarDays, Columns3, Download, Eye, EyeOff, List, MousePointerClick, Plus } from "lucide-vue-next";
import type { BoardView } from "~/utils/taskUi";

// Progress, view switcher and board-level actions above a task board.
defineProps<{
  view: BoardView;
  done: number;
  total: number;
  hideCompleted: boolean;
  selectMode: boolean;
  canManage: boolean;
  /** A background refresh is running. */
  refreshing: boolean;
  exporting: boolean;
}>();

const emit = defineEmits<{
  "update:view": [view: BoardView];
  "toggle-completed": [];
  "toggle-select": [];
  "add-section": [];
  export: [];
}>();

const { t } = useI18n();
// The kanban view is "Columns", never "Board". The views are chips (pressed = brand soft) and the
// progress bar takes the glass roles.
const viewLabel = (key: string) => t(key === "kanban" ? "tasks.views.columns" : `tasks.view.${key}`);
const VIEWS = [
  { key: "list", icon: List },
  { key: "kanban", icon: Columns3 },
  { key: "calendar", icon: CalendarDays },
] as const;
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center justify-between gap-2">
    <div class="flex items-center gap-3 text-sm text-muted-foreground">
      <span data-testid="board-progress">{{ t("tasks.progress", { done, total }) }}</span>
      <div v-if="total" class="h-1.5 w-28 overflow-hidden rounded-full bg-v2-subtle" aria-hidden="true">
        <div class="h-full w-full origin-left rounded-full bg-v2-done transition-transform duration-300 rtl:origin-right" :style="{ transform: `scaleX(${done / total})` }" />
      </div>
      <UiSpinner v-if="refreshing" class="size-4" data-testid="board-refreshing" />
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <div class="inline-flex gap-v2-4" role="group" :aria-label="t('tasks.viewLabel')">
        <button
          v-for="opt in VIEWS"
          :key="opt.key"
          type="button"
          :data-testid="`view-${opt.key}`"
          :aria-pressed="view === opt.key"
          class="cam-chip inline-flex items-center gap-1 whitespace-nowrap"
          @click="emit('update:view', opt.key)"
        >
          <component :is="opt.icon" class="size-3.5" aria-hidden="true" />
          {{ viewLabel(opt.key) }}
        </button>
      </div>
      <UiButton variant="outline" size="sm" :aria-pressed="hideCompleted" data-testid="toggle-completed" @click="emit('toggle-completed')">
        <component :is="hideCompleted ? Eye : EyeOff" class="size-3.5" aria-hidden="true" />
        {{ hideCompleted ? t("tasks.showCompleted") : t("tasks.hideCompleted") }}
      </UiButton>
      <UiButton
        v-if="canManage && view === 'list'"
        variant="outline"
        size="sm"
        data-testid="toggle-select"
        :aria-pressed="selectMode"
        :class="selectMode ? 'border-primary-400 text-primary-700' : ''"
        @click="emit('toggle-select')"
      >
        <MousePointerClick class="size-3.5" aria-hidden="true" /> {{ t("tasks.select") }}
      </UiButton>
      <UiButton v-if="canManage && view !== 'calendar'" variant="outline" size="sm" @click="emit('add-section')">
        <Plus class="size-3.5" aria-hidden="true" /> {{ t("tasks.addSection") }}
      </UiButton>
      <UiIconButton variant="outline" :label="t('tasks.exportIcs')" :disabled="exporting" @click="emit('export')">
        <Download class="size-4" />
      </UiIconButton>
    </div>
  </div>
</template>
