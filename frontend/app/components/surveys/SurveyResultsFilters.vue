<script setup lang="ts">
import { computed } from "vue";
import { X } from "lucide-vue-next";
import type { ResultsOut, SurveyFilters } from "~/types/surveys";

/** One row of filters over results and responses: dates, version, collector, place, channel. */
const props = defineProps<{ filters: SurveyFilters; options: ResultsOut["filter_options"] | null; versions: { number: number }[] }>();
const { t } = useI18n();
const active = computed(() => Object.values(props.filters).some((v) => v !== undefined && v !== null && v !== ""));
const select = "h-10 rounded-lg border border-input bg-background px-2 text-sm";
const all = (label: string) => ({ value: "", label });

function clear() {
  for (const key of Object.keys(props.filters) as (keyof SurveyFilters)[]) delete props.filters[key];
}
function set<K extends keyof SurveyFilters>(key: K, value: SurveyFilters[K] | "") {
  if (value === "" || value === null || value === undefined) delete props.filters[key];
  else props.filters[key] = value as SurveyFilters[K];
}
</script>

<template>
  <div class="flex flex-wrap items-end gap-2" data-testid="survey-filters">
    <label class="space-y-1 text-xs text-muted-foreground"><span class="block">{{ t("surveys.filters.from") }}</span>
      <input type="date" :class="select" :value="filters.date_from ?? ''" @change="set('date_from', ($event.target as HTMLInputElement).value)">
    </label>
    <label class="space-y-1 text-xs text-muted-foreground"><span class="block">{{ t("surveys.filters.to") }}</span>
      <input type="date" :class="select" :value="filters.date_to ?? ''" @change="set('date_to', ($event.target as HTMLInputElement).value)">
    </label>
    <UiSelect v-if="versions.length > 1" :model-value="filters.version ?? ''" size="sm" class="w-auto" :aria-label="t('surveys.filters.version')"
      :options="[all(t('surveys.filters.allVersions')), ...versions.map((v) => ({ value: v.number, label: `v${v.number}` }))]"
      @update:model-value="set('version', $event ? Number($event) : '')" />
    <UiSelect :model-value="filters.channel ?? ''" size="sm" class="w-auto" :aria-label="t('surveys.filters.channel')"
      :options="[all(t('surveys.filters.allChannels')), ...(['internal', 'field', 'public'] as const).map((c) => ({ value: c, label: t(`surveys.modes.${c}`) }))]"
      @update:model-value="set('channel', $event as SurveyFilters['channel'])" />
    <template v-if="options">
      <UiSelect v-if="options.collectors.length" :model-value="filters.collector_id ?? ''" size="sm" class="w-auto" :aria-label="t('surveys.filters.collector')"
        :options="[all(t('surveys.filters.allCollectors')), ...options.collectors.map((c) => ({ value: c.id, label: c.name }))]" @update:model-value="set('collector_id', $event)" />
      <UiSelect v-if="options.locations.length" :model-value="filters.location ?? ''" size="sm" class="w-auto" :aria-label="t('surveys.filters.location')"
        :options="[all(t('surveys.filters.allLocations')), ...options.locations.map((l) => ({ value: l, label: l }))]" @update:model-value="set('location', $event)" />
    </template>
    <UiButton v-if="active" size="sm" variant="ghost" @click="clear"><X class="size-4" aria-hidden="true" /> {{ t("surveys.filters.clear") }}</UiButton>
  </div>
</template>
