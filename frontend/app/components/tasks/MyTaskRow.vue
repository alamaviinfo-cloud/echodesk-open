<script setup lang="ts">
import { AlarmClockPlus, Check, PanelRightOpen, RotateCcw } from "lucide-vue-next";
import type { MyTaskItem } from "~/types";
import { labelColorClass, PRIORITY_CLASSES } from "~/utils/taskUi";
import type { SwipeDirection } from "~/utils/swipe";
import { useSwipeAction } from "~/composables/useSwipeAction";
import TaskCompleteToggle from "~/components/tasks/TaskCompleteToggle.vue";
import TaskDueChip from "~/components/tasks/TaskDueChip.vue";

/**
 * A row of My tasks. Swipe right = done (or reopen), swipe left = snooze to
 * tomorrow when the task can be edited, else open it. The tick box, the title and
 * the snooze button do the same for mouse, keyboard and screen readers.
 */
const props = defineProps<{ task: MyTaskItem; canSnooze: boolean }>();
const emit = defineEmits<{ toggle: [origin: MouseEvent | Element]; snooze: []; open: [] }>();

const { t } = useI18n();
const row = ref<HTMLElement | null>(null);
const leftAction = computed(() => (props.canSnooze && !props.task.is_completed ? "snooze" : "open"));

const swipe = useSwipeAction({
  allowed: () => ({ right: true, left: true }),
  onSwipe(direction: SwipeDirection) {
    if (direction === "right") emit("toggle", row.value ?? document.body);
    else if (leftAction.value === "snooze") emit("snooze");
    else emit("open");
  },
});
const { offset, dragging, armed } = swipe;
</script>

<template>
  <li class="relative overflow-hidden" data-testid="my-task-row" :data-echo-id="task.id">
    <!-- What a swipe will do, revealed under the row. -->
    <div
      v-if="offset !== 0"
      class="absolute inset-0 flex items-center px-5 text-sm font-semibold text-white"
      :class="offset > 0 ? (armed ? 'bg-emerald-600' : 'bg-emerald-500/80') : ['justify-end', armed ? (leftAction === 'snooze' ? 'bg-amber-600' : 'bg-primary-600') : (leftAction === 'snooze' ? 'bg-amber-500/80' : 'bg-primary-500/80')]"
      aria-hidden="true"
      data-testid="swipe-layer"
    >
      <span v-if="offset > 0" class="flex items-center gap-2">
        <component :is="task.is_completed ? RotateCcw : Check" class="size-5" />
        {{ task.is_completed ? t("daily.tasks.reopen") : t("daily.tasks.done") }}
      </span>
      <span v-else class="flex items-center gap-2">
        {{ leftAction === "snooze" ? t("daily.tasks.snoozeShort") : t("daily.tasks.open") }}
        <component :is="leftAction === 'snooze' ? AlarmClockPlus : PanelRightOpen" class="size-5" />
      </span>
    </div>

    <div
      ref="row"
      class="relative flex touch-pan-y items-center gap-3 bg-card px-4 py-2.5 focus-within:bg-slate-50 hover:bg-slate-50 [@media(pointer:coarse)]:py-3.5"
      :class="dragging ? '' : 'transition-transform duration-200 ease-out'"
      :style="offset ? { transform: `translateX(${offset}px)` } : undefined"
      @pointerdown="swipe.onPointerdown"
      @pointermove="swipe.onPointermove"
      @pointerup="swipe.onPointerup"
      @pointercancel="swipe.onPointercancel"
      @click.capture="swipe.onClickCapture"
    >
      <TaskCompleteToggle size="lg" :completed="task.is_completed" :title="task.title" @toggle="(e) => emit('toggle', e)" />
      <div class="min-w-0 flex-1">
        <button
          type="button"
          data-testid="my-task-open"
          class="block max-w-full truncate rounded text-left text-sm after:absolute after:inset-0 after:content-[''] focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-inset focus-visible:after:ring-ring [@media(pointer:coarse)]:text-base"
          :class="task.is_completed ? 'text-slate-500 line-through' : ''"
          @click="emit('open')"
        >
          {{ task.title }}
        </button>
        <div class="flex min-w-0 items-center gap-2">
          <!-- Phones: the due chip sits under the title, which keeps the width for the title. -->
          <TaskDueChip class="sm:hidden" :due-date="task.due_date" :completed="task.is_completed" />
          <NuxtLink :to="`/tasks/board/${task.board_id}`" class="relative z-10 block min-w-0 truncate text-[11px] text-slate-600 hover:text-primary-700 [@media(pointer:coarse)]:text-xs">
            {{ task.board_name }}
          </NuxtLink>
        </div>
      </div>
      <span
        v-for="label in task.labels.slice(0, 2)"
        :key="label.id"
        class="hidden shrink-0 rounded-md px-2.5 py-1 text-xs font-medium sm:inline-flex"
        :class="labelColorClass(label.color)"
      >
        {{ label.name }}
      </span>
      <span v-if="task.priority !== 'normal'" class="shrink-0 rounded-md px-2.5 py-1 text-xs font-semibold" :class="PRIORITY_CLASSES[task.priority]">
        {{ t(`tasks.priority.${task.priority}`) }}
      </span>
      <TaskDueChip class="hidden sm:inline-flex" :due-date="task.due_date" :completed="task.is_completed" />
      <UiIconButton
        v-if="canSnooze && !task.is_completed"
        size="sm"
        class="z-10 -mr-1"
        :label="t('daily.tasks.snooze', { title: task.title })"
        data-testid="my-task-snooze"
        @click="emit('snooze')"
      >
        <AlarmClockPlus class="size-4" />
      </UiIconButton>
    </div>
  </li>
</template>
