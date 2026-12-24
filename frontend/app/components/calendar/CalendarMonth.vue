<script setup lang="ts">
import { nextTick } from "vue";
import { AlertTriangle } from "lucide-vue-next";
import { addDaysIso, parseIsoDate, todayIso } from "~/utils/date";
import { monthWeeks, sameMonth, stepDay, type CalendarItem } from "~/utils/calendarGrid";

/**
 * Glass month grid: one focusable day (roving tabindex, `role="grid"`), ←→ day, ↑↓ week,
 * Home/End, PageUp/PageDown month, Enter or a click opens the day panel. A day shows up to three items and "+n daha";
 * the item chips are mouse shortcuts (the day's label names them for keyboard and screen readers). Phones show dots.
 */
const props = defineProps<{ month: string; items: CalendarItem[]; describedby?: string }>();
const focused = defineModel<string>("focused", { required: true });
const emit = defineEmits<{ "open-item": [id: string]; "open-day": [iso: string]; "leave-month": [iso: string] }>();
const { t } = useI18n();
const format = useFormat();
const VISIBLE = 3;
const grid = ref<HTMLElement | null>(null);

const weeks = computed(() => monthWeeks(props.month));
const today = todayIso();
const byDay = computed(() => {
  const map: Record<string, CalendarItem[]> = {};
  for (const item of props.items) (map[item.date] ??= []).push(item);
  return map;
});
const weekdays = computed(() => {
  const short = new Intl.DateTimeFormat(format.tag.value, { weekday: "short" });
  const long = new Intl.DateTimeFormat(format.tag.value, { weekday: "long" });
  // 2026-06-01 is a Monday; the grid is Monday-first.
  return Array.from({ length: 7 }, (_, i) => {
    const d = parseIsoDate(addDaysIso("2026-06-01", i));
    return { short: short.format(d), long: long.format(d) };
  });
});

function dayLabel(iso: string): string {
  const items = byDay.value[iso] ?? [];
  const parts = [format.date(iso, "long")];
  if (iso === today) parts.push(t("calendar.today"));
  if (items.length) parts.push(t("calendar.dayItems", { n: items.length, list: items.map((i) => i.title).join("; ") }, items.length));
  return parts.join(", ");
}

const TONE: Record<CalendarItem["tone"], string> = {
  brand: "border-v2-brand bg-v2-brand-soft text-v2-brand-text",
  problem: "border-v2-problem-border bg-v2-problem-surface text-v2-problem",
  done: "border-v2-border bg-v2-subtle text-v2-muted line-through",
  waiting: "border border-dashed border-v2-waiting-border bg-v2-surface text-v2-waiting",
  muted: "border-v2-border bg-v2-subtle text-v2-muted",
};
const DOT: Record<CalendarItem["tone"], string> = { brand: "bg-v2-brand", problem: "bg-v2-problem", done: "bg-v2-border-strong", waiting: "bg-v2-waiting", muted: "bg-v2-border-strong" };

function focusDay(iso: string) {
  void nextTick(() => grid.value?.querySelector<HTMLElement>(`[data-day="${iso}"]`)?.focus());
}

function onKeydown(event: KeyboardEvent) {
  const cell = (event.target as HTMLElement).closest<HTMLElement>("[data-day]");
  if (!cell || event.target !== cell) return;
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    emit("open-day", focused.value);
    return;
  }
  const next = stepDay(focused.value, event.key, getComputedStyle(cell).direction === "rtl");
  if (!next) return;
  event.preventDefault();
  focused.value = next;
  if (!sameMonth(next, props.month)) emit("leave-month", next);
  focusDay(next);
}

function openDay(iso: string) {
  focused.value = iso;
  emit("open-day", iso);
}
</script>

<template>
  <div ref="grid" role="grid" :aria-describedby="describedby" data-testid="calendar-month" @keydown="onKeydown">
    <div role="row" class="grid grid-cols-7 border-b border-v2-border">
      <span v-for="d in weekdays" :key="d.long" role="columnheader" :aria-label="d.long" class="px-v2-8 pb-v2-8 text-v2-caption font-v2-strong uppercase text-v2-muted">
        {{ d.short }}
      </span>
    </div>
    <div v-for="week in weeks" :key="week[0]" role="row" class="grid grid-cols-7 border-b border-v2-border">
      <div
        v-for="(iso, i) in week"
        :key="iso"
        role="gridcell"
        :data-day="iso"
        data-testid="calendar-day"
        :tabindex="iso === focused ? 0 : -1"
        :aria-selected="iso === focused"
        :aria-current="iso === today ? 'date' : undefined"
        :aria-label="dayLabel(iso)"
        class="flex min-h-[6.5rem] min-w-0 cursor-pointer flex-col items-start gap-v2-4 p-v2-4 outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-v2-brand max-sm:min-h-16"
        :class="[i ? 'border-s border-v2-border' : '', iso === focused ? 'bg-v2-brand-soft' : i > 4 ? 'bg-v2-subtle' : '']"
        @click="openDay(iso)"
      >
        <span
          class="inline-grid min-w-7 place-items-center rounded-full px-v2-4 py-px text-v2-body-sm tabular-nums"
          :class="iso === today ? 'bg-v2-brand font-v2-strong text-v2-on-brand' : sameMonth(iso, month) ? 'font-v2-strong text-v2-text' : 'text-v2-muted'"
          aria-hidden="true"
        >{{ parseIsoDate(iso).getDate() }}</span>
        <span class="flex w-full min-w-0 flex-col gap-px max-sm:hidden" aria-hidden="true">
          <button
            v-for="item in (byDay[iso] ?? []).slice(0, VISIBLE)"
            :key="item.id"
            type="button"
            tabindex="-1"
            data-testid="calendar-item"
            class="flex w-full min-w-0 items-center gap-v2-4 truncate rounded-v2-sm border-s-2 px-v2-4 text-start text-v2-caption font-v2-strong"
            :class="TONE[item.tone]"
            @click.stop="emit('open-item', item.id)"
          >
            <AlertTriangle v-if="item.tone === 'problem'" class="size-3 shrink-0" />
            <span class="truncate">{{ item.title }}</span>
          </button>
          <button
            v-if="(byDay[iso]?.length ?? 0) > VISIBLE"
            type="button"
            tabindex="-1"
            data-testid="calendar-more"
            class="px-v2-4 text-start text-v2-caption font-v2-strong text-v2-brand-text"
            @click.stop="openDay(iso)"
          >
            {{ t("calendar.more", { n: byDay[iso]!.length - VISIBLE }) }}
          </button>
        </span>
        <span v-if="byDay[iso]?.length" class="flex gap-v2-4 sm:hidden" aria-hidden="true" data-testid="calendar-dots">
          <i v-for="item in byDay[iso]!.slice(0, VISIBLE)" :key="item.id" class="size-1.5 rounded-full" :class="DOT[item.tone]" />
        </span>
      </div>
    </div>
  </div>
</template>
