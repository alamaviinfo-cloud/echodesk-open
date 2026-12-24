<script setup lang="ts">
import { computed } from "vue";
import type { DataListColumn } from "~/utils/dataList";
import type { PhotoImportDraftSummary } from "~/types/photoImport";
import { DRAFT_STATUS_FAMILY, PHOTO_IMPORT_PATH } from "~/utils/photoImport";

/**
 * My drafts (nobody else sees them), newest first; a row opens its review screen. `fresh` (the glass design): the drafts just sent,
 * whose status ring echoes once as they enter the list.
 */
const props = defineProps<{ drafts: PhotoImportDraftSummary[]; loading: boolean; error: string | null; filtered: boolean; fresh?: string[] }>();
const emit = defineEmits<{ retry: []; "clear-filters": [] }>();
const { t } = useI18n();
const fmt = useFormat();

function what(draft: PhotoImportDraftSummary): string {
  if (draft.mode === "form" && draft.round) return `${draft.round.code_prefix} · ${draft.round.name}`;
  if (draft.mode === "document") {
    const type = draft.doc_type ? t(`orphans.docTypes.${draft.doc_type}`) : "";
    return [draft.orphan?.file_number, type].filter(Boolean).join(" · ");
  }
  return draft.status === "ready" ? t("photoImport.list.rows", { n: draft.group_count }, draft.group_count) : "";
}

const columns = computed<DataListColumn<PhotoImportDraftSummary>[]>(() => [
  { key: "mode", label: t("photoImport.list.mode"), role: "primary", value: (d) => t(`photoImport.modes.${d.mode}`) },
  { key: "what", label: t("photoImport.list.what"), role: "secondary", value: what },
  { key: "status", label: t("photoImport.list.status") },
  { key: "pages", label: t("photoImport.list.pages"), numeric: true, value: (d) => d.page_count },
  { key: "unsure", label: t("photoImport.list.unsure"), numeric: true, value: (d) => (d.status === "ready" ? d.unsure_left : "") },
  { key: "created", label: t("photoImport.list.created"), value: (d) => fmt.dateTime(d.created_at) },
  { key: "expires", label: t("photoImport.list.expires"), hideBelow: "lg", value: (d) => (d.expires_at ? fmt.date(d.expires_at) : "") },
]);
const rowTo = (draft: PhotoImportDraftSummary) => `${PHOTO_IMPORT_PATH}/${draft.id}`;
</script>

<template>
  <UiDataList
    :rows="props.drafts"
    :columns="columns"
    row-key="id"
    :row-to="rowTo"
    :label="t('photoImport.list.title')"
    :loading="loading"
    :error="error"
    :filtered="filtered"
    :empty-title="t('photoImport.list.empty')"
    :empty-description="t('photoImport.list.emptyHint')"
    :filtered-title="t('photoImport.list.filteredEmpty')"
    data-testid="photo-import-drafts"
    @retry="emit('retry')"
    @clear-filters="emit('clear-filters')"
  >
    <template #cell-status="{ row }">
      <span v-if="fresh?.includes(row.id)" class="cam-import-fresh" data-fresh>
        <UiStatusBadge :family="DRAFT_STATUS_FAMILY[row.status]" :label="t(`photoImport.statuses.${row.status}`)" />
      </span>
      <UiStatusBadge v-else :family="DRAFT_STATUS_FAMILY[row.status]" :label="t(`photoImport.statuses.${row.status}`)" />
    </template>
  </UiDataList>
</template>
