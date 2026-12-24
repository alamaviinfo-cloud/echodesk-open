<script setup lang="ts">
import { computed } from "vue";
import type { DataListColumn } from "~/utils/dataList";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { ProtectionConcern } from "~/types/orphanWorkflow";

// The officers' protection records as rows (highest risk first, the order the list gives), each opening beside
// the list (`?item=`). Risk and status are words; the child's name never sits in a row.
defineProps<{ concerns: ProtectionConcern[]; panel: RecordPanel; emptyTitle: string }>();

const { t } = useI18n();
const fmt = useFormat();
const columns = computed<DataListColumn<ProtectionConcern>[]>(() => [
  { key: "type", label: t("orphans.protection.fields.type"), role: "primary", value: (c) => (c.concern_type ? t(`orphans.protection.types.${c.concern_type}`) : t("orphans.protection.statuses.draft")) },
  { key: "file", label: t("orphans.protection.fields.file"), role: "secondary", class: "font-mono", value: (c) => c.orphan?.file_number ?? t("orphans.protection.noFile") },
  { key: "risk", label: t("orphans.protection.fields.risk"), value: (c) => (c.risk_level ? t(`orphans.protection.risks.${c.risk_level}`) : "") },
  { key: "status", label: t("orphans.protection.fields.status"), value: (c) => t(`orphans.protection.statuses.${c.status}`) },
  { key: "next", label: t("orphans.protection.fields.nextFollowUp"), hideBelow: "lg", value: (c) => (c.next_follow_up_on && c.status !== "closed" ? fmt.date(c.next_follow_up_on) : "") },
]);
</script>

<template>
  <UiDataList :rows="concerns" :columns="columns" row-key="id" :label="t('orphans.protection.title')" :panel="panel" :filtered="false" :empty-title="emptyTitle" data-testid="protection-cam-rows" />
</template>
