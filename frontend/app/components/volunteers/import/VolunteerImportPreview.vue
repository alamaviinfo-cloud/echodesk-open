<script setup lang="ts">
import type { ImportRowFilter, VolunteerImportOptions, VolunteerImportPreview } from "~/types/volunteerImport";
import { filterCounts, matchesFilter, ROW_FILTERS } from "~/utils/volunteerImport";

// The checked rows with what the import will do to each, filterable by outcome, plus the options.
const props = defineProps<{ preview: VolunteerImportPreview; options: VolunteerImportOptions }>();
const emit = defineEmits<{ "update:options": [value: VolunteerImportOptions] }>();

const { t } = useI18n();
const fmt = useFormat();
// Rendering thousands of rows in a dialog is slow on phones; filters narrow the rest.
const LIMIT = 150;
const filter = ref<ImportRowFilter>("all");

const mode = computed(() => props.options.on_duplicate);
const counts = computed(() => filterCounts(props.preview.rows, mode.value));
const matching = computed(() => props.preview.rows.filter((row) => matchesFilter(row, filter.value, mode.value)));
const shown = computed(() => matching.value.slice(0, LIMIT));
const duplicates = computed(() => props.preview.summary.duplicates_existing + props.preview.summary.duplicates_in_file);
const visibleFilters = computed(() => ROW_FILTERS.filter((f) => f === "all" || counts.value[f] > 0 || f === filter.value));

watch(mode, () => {
  if (filter.value !== "all" && counts.value[filter.value] === 0) filter.value = "all";
});
</script>

<template>
  <div class="space-y-3" data-testid="import-preview">
    <VolunteerImportOptions
      :model-value="options"
      :statuses="preview.default_statuses"
      :can-update="preview.can_update"
      :duplicates="duplicates"
      @update:model-value="emit('update:options', $event)"
    />

    <div class="flex flex-wrap gap-1.5" role="group" :aria-label="t('volunteerImport.preview.filterLabel')">
      <button
        v-for="key in visibleFilters"
        :key="key"
        type="button"
        class="inline-flex min-h-8 items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors duration-150 [@media(pointer:coarse)]:min-h-11"
        :class="filter === key ? 'border-primary-300 bg-primary-50 text-primary-800' : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'"
        :aria-pressed="filter === key"
        :data-testid="`import-filter-${key}`"
        @click="filter = key"
      >
        {{ t(`volunteerImport.preview.filter.${key}`) }}
        <span class="tabular-nums text-slate-500">{{ fmt.number(counts[key]) }}</span>
      </button>
    </div>

    <EmptyState
      v-if="!matching.length"
      bare
      :variant="filter === 'all' ? undefined : 'filtered'"
      :title="t(filter === 'all' ? 'volunteerImport.preview.emptyFile' : 'volunteerImport.preview.emptyFilter')"
      @clear="filter = 'all'"
    />
    <template v-else>
      <ul class="max-h-[26rem] divide-y divide-slate-100 overflow-y-auto rounded-xl border border-slate-200" data-testid="import-rows">
        <VolunteerImportRow v-for="row in shown" :key="row.row" :row="row" :mode="mode" />
      </ul>
      <p v-if="matching.length > LIMIT" class="text-xs text-muted-foreground" data-testid="import-capped">
        {{ t("common.showingOf", { shown: LIMIT, total: matching.length }) }}
      </p>
    </template>
  </div>
</template>
