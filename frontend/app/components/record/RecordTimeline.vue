<script setup lang="ts">
import { computed, ref } from "vue";
import type { LucideIcon } from "lucide-vue-next";
import { parseIsoDate } from "~/utils/date";

export interface TimelineEvent {
  id: string;
  /** ISO date or date-time. */
  at: string;
  /** Matched by a filter's `kinds`. */
  kind: string;
  title: string;
  detail?: string;
  by?: string;
  icon?: LucideIcon;
}
export interface TimelineFilter { key: string; label: string; kinds: string[] }

/**
 * A record's timeline: newest first, grouped by
 * day under a day line that stays in view, with "All" plus one toggle per kind of event. Shows the first 30 and
 * more on request. The page builds the events from what it already read; this only lays them out.
 */
const props = withDefaults(defineProps<{
  events: TimelineEvent[];
  filters?: TimelineFilter[];
  loading?: boolean;
}>(), { filters: () => [], loading: false });

const PAGE = 30;
const { t } = useI18n();
const fmt = useFormat();
const filter = ref("all");
const shown = ref(PAGE);

const sorted = computed(() => [...props.events].sort((a, b) => b.at.localeCompare(a.at)));
const kept = computed(() => {
  const chosen = props.filters.find((item) => item.key === filter.value);
  return chosen ? sorted.value.filter((event) => chosen.kinds.includes(event.kind)) : sorted.value;
});
const days = computed(() => {
  const groups: { day: string; events: TimelineEvent[] }[] = [];
  for (const event of kept.value.slice(0, shown.value)) {
    const day = event.at.slice(0, 10);
    const last = groups.at(-1);
    if (last?.day === day) last.events.push(event);
    else groups.push({ day, events: [event] });
  }
  return groups;
});

function choose(key: string) {
  filter.value = key;
  shown.value = PAGE;
}

function dayLabel(day: string): string {
  const date = parseIsoDate(day);
  if (!date) return day;
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const diff = Math.round((start - date.getTime()) / 86_400_000);
  if (diff === 0) return t("ui.record.timeline.today");
  if (diff === 1) return t("ui.record.timeline.yesterday");
  return fmt.date(day, "long");
}

const hasTime = (at: string) => at.length > 10;
</script>

<template>
  <div class="cam-record-timeline" data-testid="record-timeline">
    <div v-if="filters.length" class="mb-v2-16 flex flex-wrap gap-v2-8" role="group" :aria-label="t('ui.record.timeline.filterLabel')">
      <UiButton
        v-for="item in [{ key: 'all', label: t('ui.record.timeline.all') }, ...filters]"
        :key="item.key"
        size="sm"
        :variant="filter === item.key ? 'secondary' : 'ghost'"
        :aria-pressed="filter === item.key"
        :data-testid="`timeline-filter-${item.key}`"
        @click="choose(item.key)"
      >
        {{ item.label }}
      </UiButton>
    </div>
    <div v-if="loading && !events.length" class="space-y-v2-12" role="status" :aria-label="t('common.loading')">
      <UiSkeleton v-for="n in 3" :key="n" class="h-10 w-full" />
    </div>
    <p v-else-if="!kept.length" class="text-v2-body-sm text-v2-muted" data-testid="timeline-empty">{{ t("ui.record.timeline.empty") }}</p>
    <template v-else>
      <section v-for="group in days" :key="group.day" :aria-label="dayLabel(group.day)">
        <h3 class="cam-record-day sticky top-14 z-10 bg-v2-surface py-v2-8 text-v2-caption font-semibold text-v2-muted">{{ dayLabel(group.day) }}</h3>
        <ol class="ms-v2-8 border-s border-v2-border">
          <li v-for="event in group.events" :key="event.id" class="relative flex gap-v2-12 py-v2-8 ps-v2-16" data-testid="timeline-event" :data-kind="event.kind">
            <span class="absolute -start-1.5 top-3.5 size-3 rounded-full border-2 border-v2-surface bg-v2-brand" aria-hidden="true" />
            <component :is="event.icon" v-if="event.icon" class="mt-0.5 size-4 shrink-0 text-v2-muted" aria-hidden="true" />
            <div class="min-w-0 flex-1">
              <p class="text-v2-body text-v2-strong">{{ event.title }}</p>
              <p v-if="event.detail" class="whitespace-pre-line text-v2-body-sm text-v2-text">{{ event.detail }}</p>
              <p class="text-v2-caption text-v2-muted">
                <time v-if="hasTime(event.at)" :datetime="event.at">{{ fmt.time(event.at) }}</time>
                <template v-if="event.by"><template v-if="hasTime(event.at)"> · </template>{{ event.by }}</template>
              </p>
            </div>
          </li>
        </ol>
      </section>
      <UiButton v-if="kept.length > shown" variant="ghost" size="sm" class="mt-v2-8" data-testid="timeline-more" @click="shown += PAGE">
        {{ t("ui.record.timeline.more") }}
      </UiButton>
    </template>
  </div>
</template>
