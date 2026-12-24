<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { ImportPreviewRow } from "~/types/orphans";
import { ROW_FILTERS, filterCounts, matchesFilter, type RowFilter } from "~/utils/orphanImport";
import OrphanImportRow from "~/components/orphans/OrphanImportRow.vue";

// The preview's rows behind a filter (problems first when there are any), 50 at a time: a sheet may hold 2,000.
const props = defineProps<{ rows: ImportPreviewRow[]; fieldOrder: readonly string[] }>();

const { t } = useI18n();
const PAGE = 50;
const CHIP = "inline-flex min-h-9 items-center gap-v2-4 rounded-full border px-v2-12 text-v2-body-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:min-h-11";
const counts = computed(() => filterCounts(props.rows));
const filter = ref<RowFilter>(counts.value.problems ? "problems" : "all");
const limit = ref(PAGE);
const filters = computed(() => ROW_FILTERS.filter((key) => key === "all" || key === filter.value || counts.value[key] > 0));
const shown = computed(() => props.rows.filter((row) => matchesFilter(row, filter.value)));

// A new preview (another mapping) keeps the filter while it still finds rows.
watch(() => props.rows, () => {
  limit.value = PAGE;
  if (!counts.value[filter.value]) filter.value = counts.value.problems ? "problems" : "all";
});
watch(filter, () => (limit.value = PAGE));
</script>

<template>
  <div class="space-y-v2-8" data-testid="orphan-import-rows">
    <div class="flex flex-wrap gap-v2-4" role="group" :aria-label="t('orphans.import.rows.filterLabel')">
      <button
        v-for="key in filters"
        :key="key"
        type="button"
        :aria-pressed="filter === key"
        :class="[CHIP, filter === key ? 'border-v2-brand bg-v2-brand-soft text-v2-brand-text' : 'border-v2-border bg-v2-surface text-v2-text hover:bg-v2-subtle']"
        :data-testid="`import-filter-${key}`"
        @click="filter = key"
      >
        {{ t(`orphans.import.rows.filters.${key}`) }}
        <span class="tabular-nums text-v2-muted">{{ counts[key] }}</span>
      </button>
    </div>
    <EmptyState v-if="!shown.length" bare variant="filtered" :title="t('orphans.import.rows.none')" @clear="filter = 'all'" />
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface">
      <OrphanImportRow v-for="row in shown.slice(0, limit)" :key="row.row" :row="row" :field-order="fieldOrder" />
    </ul>
    <div v-if="shown.length > limit" class="flex justify-center">
      <UiButton variant="outline" size="sm" data-testid="import-rows-more" @click="limit += PAGE">{{ t("common.loadMore") }}</UiButton>
    </div>
  </div>
</template>
