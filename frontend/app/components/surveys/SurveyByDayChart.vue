<script setup lang="ts">
import { computed } from "vue";

/**
 * Responses per day as small columns (one series, primary hue, 2 px gaps, rounded tops on the baseline). Each
 * column names its day and count on hover/focus; the busiest day and the total stay as text beside it.
 */
const props = defineProps<{ days: { date: string; count: number }[] }>();
const { t } = useI18n();
const fmt = useFormat();
const HEIGHT = 64;
const WIDTH = 8;
const GAP = 2;
const top = computed(() => Math.max(1, ...props.days.map((d) => d.count)));
const busiest = computed(() => props.days.reduce<{ date: string; count: number } | null>((best, d) => (!best || d.count > best.count ? d : best), null));
const height = (count: number) => Math.max(2, Math.round((count / top.value) * HEIGHT));
</script>

<template>
  <figure v-if="days.length" class="space-y-1" data-testid="survey-by-day">
    <div class="overflow-x-auto" dir="ltr">
      <svg :width="days.length * (WIDTH + GAP)" :height="HEIGHT" role="img" :aria-label="t('surveys.results.byDayLabel', { n: days.length })" class="block">
        <rect
          v-for="(day, index) in days"
          :key="day.date"
          :x="index * (WIDTH + GAP)"
          :y="HEIGHT - height(day.count)"
          :width="WIDTH"
          :height="height(day.count)"
          rx="2"
          class="fill-primary"
        >
          <title>{{ fmt.date(day.date) }}: {{ day.count }}</title>
        </rect>
      </svg>
    </div>
    <figcaption v-if="busiest" class="text-xs text-muted-foreground">
      {{ t("surveys.results.byDayCaption", { from: fmt.date(days[0]!.date), to: fmt.date(days.at(-1)!.date), day: fmt.date(busiest.date), n: busiest.count }) }}
    </figcaption>
  </figure>
</template>
