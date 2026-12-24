<script setup lang="ts">
import { Download } from "lucide-vue-next";
import UiButton from "~/components/ui/Button.vue";

/**
 * A list's export as one entry of the header's "⋯" sheet, however many file formats it has ("Download XLSX" and
 * "Download CSV" were two header buttons). One format: one "Export" row. Several: a "Export" heading over one row
 * per format. No formats (no permission): nothing, so a "⋯" holding nothing else does not show. Made for a folded
 * `UiActionBar` (`wide-keep`), never its primary.
 */
type ExportFormat = "csv" | "xlsx";
const props = withDefaults(defineProps<{ formats: readonly ExportFormat[]; testidPrefix?: string }>(), { testidPrefix: "people-export" });
const emit = defineEmits<{ pick: [format: ExportFormat] }>();

const { t } = useI18n();
</script>

<template>
  <UiButton v-if="formats.length === 1" variant="outline" :data-testid="`${props.testidPrefix}-${formats[0]}`" @click="emit('pick', formats[0] as ExportFormat)">
    <Download class="size-4" aria-hidden="true" /> {{ t("people.export") }}
  </UiButton>
  <template v-else-if="formats.length">
    <p class="mt-v2-4 border-t border-v2-border px-v2-12 pb-v2-4 pt-v2-8 first:mt-0 first:border-t-0 text-v2-caption font-v2-strong text-v2-muted" data-testid="export-group-heading">{{ t("people.export") }}</p>
    <UiButton v-for="format in formats" :key="format" variant="outline" :data-testid="`${props.testidPrefix}-${format}`" @click="emit('pick', format)">
      <Download class="size-4" aria-hidden="true" /> {{ t(`people.exportFormats.${format}`) }}
    </UiButton>
  </template>
</template>
