<script setup lang="ts">
import type { SupervisionFileRow } from "~/types/orphanWorkflow";

// One supervisor list of files (due or overdue visits, files without a recent update, missing intake visits,
// expiring documents, reassessments): number · name, the one date that matters for that list, the responsible
// worker; each row opens the file.
defineProps<{ rows: SupervisionFileRow[]; detail: "visit" | "update" | "document" | "assessment" | "none" }>();

const { t, te } = useI18n();
const fmt = useFormat();
const docType = (code: string) => (te(`orphans.docTypes.${code}`) ? t(`orphans.docTypes.${code}`) : code);
</script>

<template>
  <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border" data-testid="supervision-list">
    <li v-for="row in rows" :key="`${row.orphan_id}:${row.doc_type ?? ''}`">
      <NuxtLink :to="`/orphans/${row.orphan_id}`" class="flex flex-wrap items-baseline gap-x-v2-8 gap-y-v2-4 px-v2-12 py-v2-8 hover:bg-v2-subtle">
        <span class="font-mono text-v2-body-sm">{{ row.file_number }}</span>
        <span class="min-w-0 flex-1 truncate font-medium">{{ row.full_name }}</span>
        <span v-if="detail === 'visit' && row.next_visit_date" class="text-v2-body-sm text-v2-muted">{{ t("orphans.visits.nextVisitOn", { date: fmt.date(row.next_visit_date) }) }}</span>
        <span v-else-if="detail === 'update' && row.last_update" class="text-v2-body-sm text-v2-muted" data-testid="supervision-last-update">{{ t("orphans.visits.lastUpdateOn", { date: fmt.date(row.last_update) }) }}</span>
        <span v-else-if="detail === 'document'" class="flex items-center gap-v2-8 text-v2-body-sm text-v2-muted">
          {{ docType(row.doc_type ?? "") }}<template v-if="row.valid_until"> · {{ fmt.date(row.valid_until) }}</template>
          <UiStatusBadge v-if="row.expired" family="problem" :label="t('orphans.visits.expired')" />
        </span>
        <span v-else-if="detail === 'assessment'" class="text-v2-body-sm text-v2-muted">
          {{ t("orphans.visits.lastAssessment") }}: {{ row.last_assessment ? fmt.date(row.last_assessment) : t("orphans.visits.none") }}
        </span>
        <span v-if="row.responsible_worker" class="w-full text-v2-caption text-v2-muted md:w-auto">{{ row.responsible_worker.name }}</span>
      </NuxtLink>
    </li>
  </ul>
</template>
