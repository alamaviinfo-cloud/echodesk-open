<script setup lang="ts">
import { computed } from "vue";
import { CircleCheck } from "lucide-vue-next";
import type { PhotoImportResult } from "~/types/photoImport";

/**
 * What an approval wrote, through the importer's own batch: the counts, the rows (only right after approving: the
 * server keeps no content) and where the import is undone (the importer's own history) or the document now lives.
 */
const props = defineProps<{ result: PhotoImportResult }>();
const { t, te } = useI18n();

const undoLink = computed(() => {
  if (props.result.kind === "orphan_import") return "/orphans/import";
  if (props.result.kind === "assessment_import") return "/assessments?tab=import";
  return props.result.orphan_id ? `/orphans/${props.result.orphan_id}?tab=documents` : "";
});
// A list row names the child and the file opened; a form's household its head and the assessment code.
const rows = computed(() => (props.result.rows ?? [])
  .map((row) => ({ row: row.row, result: row.result, name: row.name ?? row.head_name ?? "", file_number: row.file_number ?? row.code ?? "" }))
  .filter((row) => row.name || row.file_number || row.result));
const resultLabel = (result: string | undefined) => (result && te(`photoImport.result.rowResults.${result}`) ? t(`photoImport.result.rowResults.${result}`) : result ?? "");
</script>

<template>
  <div class="space-y-v2-12 rounded-v2-md border border-v2-done-border bg-v2-done-surface p-v2-12" data-testid="photo-import-result" role="status">
    <p class="flex items-center gap-v2-8 font-v2-strong text-v2-done">
      <CircleCheck class="size-4" aria-hidden="true" /> {{ t(`photoImport.result.title.${result.kind}`) }}
    </p>
    <p v-if="result.kind !== 'document'" class="text-v2-body-sm text-v2-text" data-testid="photo-import-result-counts">
      {{ t("photoImport.result.counts", { created: result.created, skipped: result.skipped, failed: result.failed }) }}
    </p>
    <ul v-if="rows.length" class="max-h-64 space-y-v2-4 overflow-y-auto text-v2-body-sm" data-testid="photo-import-result-rows">
      <li v-for="(row, i) in rows" :key="i" class="flex flex-wrap gap-v2-8">
        <span v-if="row.row" class="tabular-nums text-v2-muted">{{ t("photoImport.result.row", { n: row.row }) }}</span>
        <span class="text-v2-strong">{{ row.name }}</span>
        <span class="text-v2-muted">{{ resultLabel(row.result) }}</span>
        <span v-if="row.file_number" class="font-mono text-v2-muted">{{ row.file_number }}</span>
      </li>
    </ul>
    <NuxtLink v-if="undoLink" :to="undoLink" class="inline-block text-v2-body-sm text-v2-brand-text hover:underline" data-testid="photo-import-result-link">
      {{ t(`photoImport.result.link.${result.kind}`) }}
    </NuxtLink>
  </div>
</template>
