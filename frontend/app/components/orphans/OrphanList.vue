<script setup lang="ts">
import { computed } from "vue";
import type { DataListColumn } from "~/utils/dataList";
import type { OrphanRow } from "~/types/orphans";
import type { RecordPanel } from "~/composables/useRecordPanel";
import { classWords, statusFamily } from "~/utils/orphans";
import { ageText } from "~/utils/date";

// The files as a table (cards on phones). A row opens the file beside the list (`?item=`) through `panel`.
defineProps<{
  rows: OrphanRow[];
  loading: boolean;
  error: string | null;
  filtered: boolean;
  total: number;
  panel?: RecordPanel;
}>();
const emit = defineEmits<{ retry: []; "clear-filters": [] }>();

const { t } = useI18n();
const fmt = useFormat();

const columns = computed<DataListColumn<OrphanRow>[]>(() => [
  { key: "full_name", label: t("orphans.fields.child_name"), role: "primary" },
  { key: "file_number", label: t("orphans.fields.file_number"), role: "secondary", class: "font-mono whitespace-nowrap" },
  { key: "age", label: t("orphans.fields.age"), numeric: true, value: (r) => ageText(r.age, r.age_estimated) || null },
  // All the child's groups, so a class filter's matches read right (a double orphan is listed under "paternal" too).
  { key: "orphan_class", label: t("orphans.fields.orphan_class"), value: (r) => classWords(t, r.orphan_class, r.classes) },
  { key: "status", label: t("orphans.list.status") },
  { key: "waiting_days", label: t("orphans.fields.waiting_days"), numeric: true, hideBelow: "lg", value: (r) => (r.on_waiting_list ? t("orphans.list.days", { n: r.waiting_days ?? 0 }, r.waiting_days ?? 0) : "") },
  { key: "worker", label: t("orphans.fields.responsible_worker"), hideBelow: "xl", value: (r) => r.responsible_worker?.name ?? "" },
  { key: "open_items", label: t("orphans.list.openItems"), numeric: true, value: (r) => (r.open_items ? fmt.number(r.open_items) : "") },
]);
</script>

<template>
  <UiDataList
    :rows="rows"
    :columns="columns"
    row-key="id"
    :label="t('orphans.title')"
    :row-to="(row: OrphanRow) => `/orphans/${row.id}`"
    :panel="panel"
    :loading="loading"
    :error="error"
    :filtered="filtered"
    :total="total"
    :empty-title="t('orphans.list.empty')"
    :empty-description="t('orphans.list.emptyHint')"
    data-testid="orphan-list"
    @retry="emit('retry')"
    @clear-filters="emit('clear-filters')"
  >
    <template #cell-status="{ row }">
      <UiStatusBadge :family="statusFamily(row.status)" :label="t(`orphans.statuses.${row.status}`)" />
    </template>
    <template #empty-actions><slot name="empty-actions" /></template>
    <template #footer><slot name="footer" /></template>
  </UiDataList>
</template>
