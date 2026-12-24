<script setup lang="ts">
import { computed } from "vue";
import { AlertTriangle, ArrowRight, Lock, Sparkles } from "lucide-vue-next";
import type { ImportPreview } from "~/types/orphans";
import { IMPORT_NEEDS, fieldOptions, type Mapping } from "~/utils/orphanImport";

// Which column fills which field: the server's guess, changed here column by column ("Aktarma" = leave it out).
// Every change is previewed again by the server; identity columns never show their values.
const props = defineProps<{ preview: ImportPreview; mapping: Mapping; busy: boolean; error: string }>();
const emit = defineEmits<{ "update:mapping": [value: Mapping] }>();

const { t } = useI18n();
const mappedCount = computed(() => props.mapping.filter(Boolean).length);
const missing = computed(() => props.preview.missing_required.map((key) => t(`orphans.import.missing.${key}`)).join(", "));
// What the server checks (a name and a household), not the field list's `required` flag: a last name may be empty.
const needs = Object.keys(IMPORT_NEEDS).map((key) => t(`orphans.import.missing.${key}`)).join("; ");

function setField(index: number, value: string) {
  const next = [...props.mapping];
  next[index] = value || null;
  emit("update:mapping", next);
}
</script>

<template>
  <div class="space-y-v2-12" data-testid="orphan-import-mapping">
    <p class="text-v2-body-sm text-v2-muted">
      {{ t("orphans.import.mapping.intro", { file: preview.file_name, rows: preview.summary.total, mapped: mappedCount, total: preview.columns.length }) }}
      <span class="block" data-testid="import-needs">{{ preview.on_existing === "update" ? t("orphans.import.mapping.needsUpdate", { fields: needs }) : t("orphans.import.mapping.needs", { fields: needs }) }}</span>
    </p>
    <p
      v-if="preview.missing_required.length"
      class="flex items-start gap-v2-8 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-text"
      role="alert"
      data-testid="import-missing"
    >
      <AlertTriangle class="mt-0.5 size-4 shrink-0 text-v2-waiting" aria-hidden="true" />
      {{ t("orphans.import.mapping.missing", { fields: missing }) }}
    </p>
    <p v-if="error" class="text-v2-body-sm text-v2-problem" role="alert" data-testid="import-mapping-error">{{ error }}</p>

    <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface" :aria-busy="busy || undefined">
      <li
        v-for="column in preview.columns"
        :key="column.index"
        class="grid gap-v2-8 px-v2-12 py-v2-8 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,16rem)] md:items-center"
        :data-testid="`import-column-${column.index}`"
      >
        <div class="min-w-0">
          <p class="flex items-center gap-v2-4 truncate text-v2-body font-v2-strong text-v2-strong">
            {{ column.header || t("orphans.import.mapping.untitled", { n: column.index + 1 }) }}
            <template v-if="column.auto && mapping[column.index] === column.field">
              <Sparkles class="size-3.5 shrink-0 text-v2-brand-text" aria-hidden="true" />
              <span class="sr-only">{{ t("orphans.import.mapping.auto") }}</span>
            </template>
          </p>
          <p v-if="column.samples_hidden" class="flex items-center gap-v2-4 text-v2-caption text-v2-muted" data-testid="import-samples-hidden">
            <Lock class="size-3" aria-hidden="true" /> {{ t("orphans.import.mapping.samplesHidden") }}
          </p>
          <p v-else class="truncate text-v2-caption text-v2-muted">
            {{ column.samples.join(" · ") || t("orphans.import.mapping.noSamples") }}
          </p>
        </div>
        <ArrowRight class="hidden size-4 text-v2-muted md:block rtl:-scale-x-100" aria-hidden="true" />
        <UiSelect
          :model-value="mapping[column.index] ?? ''"
          :options="fieldOptions(preview, mapping, column.index, t)"
          :placeholder="t('orphans.import.mapping.ignore')"
          :disabled="busy"
          :aria-label="t('orphans.import.mapping.fieldFor', { column: column.header || column.index + 1 })"
          :data-testid="`import-field-${column.index}`"
          @update:model-value="setField(column.index, $event)"
        />
      </li>
    </ul>
    <p class="text-v2-caption text-v2-muted">{{ t("orphans.import.mapping.hint") }}</p>
  </div>
</template>
