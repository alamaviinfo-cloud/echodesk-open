<script setup lang="ts">
import { computed } from "vue";
import { Image, MapPin } from "lucide-vue-next";
import type { QuestionResult, SurveyLang } from "~/types/surveys";
import SurveyBars from "~/components/surveys/SurveyBars.vue";
import { osmLink } from "~/utils/surveys/display";
import { localized } from "~/utils/surveys/text";

/** One question's results: counts per option, numbers' statistics, the rating spread, latest texts, places, media. */
const props = defineProps<{ result: QuestionResult; lang: SurveyLang; fallbackLang: SurveyLang; total: number }>();
const { t } = useI18n();
const fmt = useFormat();
const text = (value: Parameters<typeof localized>[0]) => localized(value, props.lang, props.fallbackLang);
const optionRows = computed(() => props.result.options.map((o) => ({
  key: o.value,
  label: props.result.type === "yes_no" ? t(`surveys.renderer.${o.value === "yes" ? "yes" : "no"}`) : text(o.label) || o.value,
  count: o.count,
})));
const ratingRows = computed(() => props.result.distribution.map((d) => ({ key: String(d.value), label: String(d.value), count: d.count })));
const STATS = ["count", "mean", "median", "min", "max"] as const;
</script>

<template>
  <UiCard class="space-y-3 p-4" :data-result="result.key">
    <header class="space-y-1">
      <h3 class="font-semibold leading-snug">{{ text(result.text) || result.key }}</h3>
      <p class="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <span>{{ t(`surveys.types.${result.type}`) }}</span>
        <span>· {{ t("surveys.results.answered", { n: result.answered, total }) }}</span>
        <UiBadge v-if="result.removed">{{ t("surveys.results.removed") }}</UiBadge>
        <UiBadge v-if="result.sensitive" variant="warning">{{ t("surveys.results.sensitive") }}</UiBadge>
      </p>
    </header>

    <UiHiddenValue v-if="result.hidden" :label="t('surveys.results.hiddenSensitive')" />
    <template v-else>
      <SurveyBars v-if="optionRows.length" :rows="optionRows" :base="result.answered" />
      <dl v-if="result.stats" class="grid grid-cols-5 gap-2 text-center" data-testid="survey-stats">
        <div v-for="key in STATS" :key="key" class="rounded-lg bg-surface-muted px-1 py-2">
          <dt class="text-[11px] text-muted-foreground">{{ t(`surveys.results.stats.${key}`) }}</dt>
          <dd class="font-semibold tabular-nums">{{ result.stats[key] === null ? "—" : fmt.number(result.stats[key]!, key === "count" ? 0 : 2) }}</dd>
        </div>
      </dl>
      <SurveyBars v-if="ratingRows.length" :rows="ratingRows" :base="result.answered" />
      <p v-if="result.dates" class="text-sm">{{ t("surveys.results.dateRange", { from: result.dates.min ? fmt.date(result.dates.min) : "—", to: result.dates.max ? fmt.date(result.dates.max) : "—" }) }}</p>
      <ul v-if="result.texts.length" class="max-h-64 space-y-1.5 overflow-y-auto">
        <li v-for="item in result.texts" :key="item.response_id" class="rounded-lg bg-surface-muted px-3 py-2 text-sm">
          <p class="whitespace-pre-line" dir="auto">{{ item.value }}</p>
          <p class="text-xs text-muted-foreground">{{ fmt.dateTime(item.submitted_at) }}</p>
        </li>
      </ul>
      <ul v-if="result.points.length" class="max-h-48 space-y-1 overflow-y-auto text-sm">
        <li v-for="point in result.points" :key="point.response_id" class="flex items-center gap-2">
          <MapPin class="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          <span class="tabular-nums" dir="ltr">{{ fmt.number(point.lat, 5) }}, {{ fmt.number(point.lng, 5) }}</span>
          <a :href="osmLink(point.lat, point.lng)" target="_blank" rel="noopener noreferrer" class="text-primary underline underline-offset-2">{{ t("surveys.results.openMap") }}</a>
        </li>
      </ul>
      <p v-if="result.type === 'photo' || result.type === 'signature'" class="flex items-center gap-2 text-sm"><Image class="size-4 text-muted-foreground" aria-hidden="true" /> {{ t("surveys.results.mediaCount", { n: result.media_count }, result.media_count) }}</p>
    </template>
  </UiCard>
</template>
