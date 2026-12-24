<script setup lang="ts">
import { AlertTriangle, ChevronLeft, ChevronRight } from "lucide-vue-next";
import { addDaysIso } from "~/utils/date";
import type { CalendarItem } from "~/utils/calendarGrid";

/**
 * The day of a glass calendar in the side panel (bottom sheet on phones): the day's items, each opening its record, and
 * the previous / next day. Not a page of its own, so the calendar stays where it was.
 */
const props = defineProps<{ day: string | null; items: CalendarItem[] }>();
const emit = defineEmits<{ close: []; "open-item": [id: string]; step: [iso: string] }>();
const { t } = useI18n();
const format = useFormat();

const dayItems = computed(() => (props.day ? props.items.filter((item) => item.date === props.day) : []));
</script>

<template>
  <UiDrawer :open="!!day" :title="day ? format.date(day, 'long') : ''" @close="emit('close')">
    <div v-if="day" class="space-y-v2-16 p-v2-16" data-testid="calendar-day-panel">
      <div class="flex items-center gap-v2-4">
        <UiIconButton size="sm" :label="t('calendar.prevDay')" data-testid="calendar-day-prev" @click="emit('step', addDaysIso(day, -1))">
          <ChevronLeft class="size-4 rtl:-scale-x-100" />
        </UiIconButton>
        <UiIconButton size="sm" :label="t('calendar.nextDay')" data-testid="calendar-day-next" @click="emit('step', addDaysIso(day, 1))">
          <ChevronRight class="size-4 rtl:-scale-x-100" />
        </UiIconButton>
        <p class="ms-v2-8 text-v2-body-sm text-v2-muted">{{ t("calendar.dayCount", { n: dayItems.length }, dayItems.length) }}</p>
      </div>
      <ul v-if="dayItems.length" class="divide-y divide-v2-border">
        <li v-for="item in dayItems" :key="item.id">
          <button
            type="button"
            class="flex w-full items-center gap-v2-8 py-v2-12 text-start text-v2-body hover:text-v2-brand-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-v2-brand"
            :class="item.tone === 'done' ? 'text-v2-muted line-through' : 'text-v2-text'"
            data-testid="calendar-day-item"
            @click="emit('open-item', item.id)"
          >
            <AlertTriangle v-if="item.tone === 'problem'" class="size-4 shrink-0 text-v2-problem" aria-hidden="true" />
            <span class="min-w-0 flex-1 truncate">{{ item.title }}</span>
            <span v-if="item.tone === 'problem'" class="text-v2-caption text-v2-problem">{{ t("calendar.late") }}</span>
          </button>
        </li>
      </ul>
      <p v-else class="text-v2-body text-v2-muted">{{ t("calendar.dayEmpty") }}</p>
    </div>
  </UiDrawer>
</template>
