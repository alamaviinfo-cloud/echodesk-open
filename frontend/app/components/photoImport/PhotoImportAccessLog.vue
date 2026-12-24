<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { DataListColumn } from "~/utils/dataList";
import type { PhotoImportLogRow } from "~/types/photoImport";
import { usePhotoImport } from "~/composables/usePhotoImport";

/**
 * The feature's own append-only book (`orphans.settings` holders): every send with its pages' fingerprints, model,
 * cost and outcome; every draft opened, approved, rejected, deleted or purged; the switch. Never any content.
 */
const LIMIT = 200;
const { t, te } = useI18n();
const fmt = useFormat();
const charity = useCharity();
const client = usePhotoImport();

const rows = ref<PhotoImportLogRow[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);

async function load() {
  if (!charity.current.value?.id) return;
  loading.value = true;
  try {
    rows.value = await client.accessLog(LIMIT);
    error.value = null;
  } catch (err) {
    error.value = client.resolveError(err);
  } finally {
    loading.value = false;
  }
}
watch(() => charity.current.value?.id, () => void load(), { immediate: true });

const outcome = (row: PhotoImportLogRow) => {
  if (row.outcome === "failed") return row.code ? client.resolveError({ detail: row.code }) : t("photoImport.log.failed");
  return row.outcome === "ok" ? t("photoImport.log.ok") : "";
};
const fingerprints = (row: PhotoImportLogRow) => row.page_sha256.map((sha) => sha.slice(0, 12)).join(" ");
const columns = computed<DataListColumn<PhotoImportLogRow>[]>(() => [
  { key: "action", label: t("photoImport.log.action"), role: "primary", value: (r) => (te(`photoImport.logActions.${r.action}`) ? t(`photoImport.logActions.${r.action}`) : r.action) },
  { key: "at", label: t("photoImport.log.at"), role: "secondary", value: (r) => fmt.dateTime(r.at) },
  { key: "user", label: t("photoImport.log.user"), value: (r) => r.user?.name ?? "" },
  { key: "mode", label: t("photoImport.log.mode"), value: (r) => (r.mode ? t(`photoImport.modes.${r.mode}`) : "") },
  { key: "pages", label: t("photoImport.log.pages"), numeric: true, value: (r) => (r.page_count || "") },
  { key: "cost", label: t("photoImport.log.cost"), numeric: true, value: (r) => (r.cost_usd ? fmt.money(r.cost_usd, "USD", 4) : "") },
  { key: "outcome", label: t("photoImport.log.outcome"), value: outcome },
  { key: "model", label: t("photoImport.log.model"), hideBelow: "xl", class: "font-mono", value: (r) => r.model },
  { key: "sha", label: t("photoImport.log.sha"), hideBelow: "xl", class: "font-mono", value: fingerprints },
]);
</script>

<template>
  <UiDataList
    :rows="rows"
    :columns="columns"
    row-key="id"
    :label="t('photoImport.log.title')"
    :loading="loading"
    :error="error"
    :empty-title="t('photoImport.log.empty')"
    data-testid="photo-import-log"
    @retry="load"
  />
</template>
