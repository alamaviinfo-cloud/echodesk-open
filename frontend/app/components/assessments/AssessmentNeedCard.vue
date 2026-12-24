<script setup lang="ts">
import { computed } from "vue";
import type { NeedFilterSummary } from "~/types/assessments";
import { needProgress, subEntries } from "~/utils/assessments/needs";

/** One of the six needs: its count in its unit, the round's target as a bar, the sub-counts. */
const props = defineProps<{ card: NeedFilterSummary }>();
const emit = defineEmits<{ open: [] }>();
const { t } = useI18n();
const fmt = useFormat();
const progress = computed(() => needProgress(props.card));
const subs = computed(() => subEntries(props.card));
// Sub-counts are intervention keys (kits, service kinds).
const subLabel = (key: string) => t(`assessments.choices.interventions.${key}`);
</script>

<template>
  <li class="relative flex flex-col gap-v2-8 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16 transition-colors duration-150 hover:bg-v2-subtle" :data-testid="`need-card-${card.key}`">
    <button type="button" class="text-start font-semibold leading-snug after:absolute after:inset-0" @click="emit('open')">
      {{ t(`assessments.needs.keys.${card.key}.title`) }}
    </button>
    <p class="text-sm text-v2-muted">{{ t(`assessments.needs.keys.${card.key}.hint`) }}</p>
    <p class="flex items-baseline gap-v2-8">
      <span class="text-v2-display font-v2-strong tabular-nums">{{ fmt.number(card.count) }}</span>
      <span class="text-sm text-v2-muted">{{ t(`assessments.needs.unit.${card.unit}`, card.count) }}</span>
      <span v-if="card.unit === 'people'" class="ms-auto text-sm tabular-nums text-v2-muted">{{ t("assessments.needs.inHouseholds", { n: fmt.number(card.households) }, card.households) }}</span>
    </p>
    <div v-if="progress" class="space-y-v2-4">
      <div
        class="h-2 overflow-hidden rounded-full bg-v2-subtle"
        role="progressbar"
        :aria-valuenow="progress.percent"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-label="t('assessments.needs.targetLabel')"
      >
        <div class="h-full rounded-full" :class="progress.reached ? 'bg-v2-done' : 'bg-v2-brand'" :style="{ width: `${progress.percent}%` }" />
      </div>
      <p class="flex justify-between text-sm tabular-nums">
        <span>{{ t("assessments.needs.ofTarget", { count: fmt.number(progress.count), target: fmt.number(progress.target) }) }}</span>
        <span class="text-v2-muted">{{ progress.reached ? t("assessments.needs.reached") : t("assessments.needs.remaining", { n: fmt.number(progress.remaining) }) }}</span>
      </p>
    </div>
    <ul v-if="subs.length" class="flex flex-wrap gap-v2-4">
      <li v-for="[key, n] in subs" :key="key" class="rounded-full bg-v2-subtle px-v2-8 py-0.5 text-xs">
        {{ subLabel(key) }} <span class="font-v2-strong tabular-nums">{{ fmt.number(n) }}</span>
      </li>
    </ul>
  </li>
</template>
