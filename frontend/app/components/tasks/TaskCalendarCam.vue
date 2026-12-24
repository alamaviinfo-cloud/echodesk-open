<script setup lang="ts">
import { useId } from "vue";
import type { TaskListItem } from "~/types";
import { parseIsoDate, toIsoDate, todayIso } from "~/utils/date";
import { addMonthsIso, monthFocus, monthStartIso, sameMonth, type CalendarItem } from "~/utils/calendarGrid";
import { isOverdue } from "~/utils/taskUi";
import CalendarFrame from "~/components/calendar/CalendarFrame.vue";
import CalendarMonth from "~/components/calendar/CalendarMonth.vue";
import CalendarDayPanel from "~/components/calendar/CalendarDayPanel.vue";

/**
 * The task month (`TaskCalendar`, `/tasks/board/[id]`) in the glass calendar frame. The month is `TaskCalendar`'s cursor, so the range it reports (and loads) is unchanged.
 */
const props = defineProps<{ tasks: TaskListItem[] }>();
const cursor = defineModel<Date>("cursor", { required: true });
const emit = defineEmits<{ "open-task": [id: string] }>();
const { t } = useI18n();
const format = useFormat();
const hintId = useId();

const month = computed(() => monthStartIso(toIsoDate(cursor.value)));
const focused = ref(monthFocus(month.value, todayIso()));
const openDay = ref<string | null>(null);
const grid = ref<HTMLElement | null>(null);

const period = computed(() => new Intl.DateTimeFormat(format.tag.value, { month: "long", year: "numeric" }).format(cursor.value));
const items = computed<CalendarItem[]>(() => props.tasks.map((task) => ({
  id: task.id,
  date: task.due_date!.slice(0, 10),
  title: task.title,
  tone: task.is_completed ? "done" : isOverdue(task.due_date, task.is_completed) ? "problem" : "brand",
})));

/** A period change slides the grid ±18 px and fades it in (only a fade with reduced motion); the end state is in the DOM. */
function slide(direction: number) {
  const el = grid.value;
  if (!el?.animate || !direction) return;
  const reduced = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const rtl = getComputedStyle(el).direction === "rtl" ? -1 : 1;
  el.animate(
    reduced ? [{ opacity: 0 }, { opacity: 1 }] : [{ opacity: 0, transform: `translateX(${direction * rtl * 18}px)` }, { opacity: 1, transform: "none" }],
    { duration: reduced ? 120 : 220, easing: "cubic-bezier(.2,.7,.2,1)" },
  );
}

function goTo(iso: string, focus?: string) {
  const direction = Math.sign(monthStartIso(iso).localeCompare(month.value));
  cursor.value = parseIsoDate(monthStartIso(iso));
  focused.value = focus ?? monthFocus(iso, todayIso());
  slide(direction);
}

function stepDay(iso: string) {
  if (!sameMonth(iso, month.value)) goTo(iso, iso);
  focused.value = iso;
  openDay.value = iso;
}

function openTask(id: string) {
  openDay.value = null;
  emit("open-task", id);
}
</script>

<template>
  <CalendarFrame
    :period="period"
    :prev-label="t('tasks.prevMonth')"
    :next-label="t('tasks.nextMonth')"
    @prev="goTo(addMonthsIso(month, -1))"
    @next="goTo(addMonthsIso(month, 1))"
    @today="goTo(todayIso())"
  >
    <div ref="grid">
      <CalendarMonth
        v-model:focused="focused"
        :month="month"
        :items="items"
        :describedby="hintId"
        @open-item="openTask"
        @open-day="(iso: string) => (openDay = iso)"
        @leave-month="(iso: string) => goTo(iso, iso)"
      />
    </div>
    <p :id="hintId" class="sr-only">{{ t("calendar.keyboardHint") }}</p>
    <CalendarDayPanel :day="openDay" :items="items" @close="openDay = null" @open-item="openTask" @step="stepDay" />
  </CalendarFrame>
</template>
