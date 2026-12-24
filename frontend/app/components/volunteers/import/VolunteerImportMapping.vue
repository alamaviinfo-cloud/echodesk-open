<script setup lang="ts">
import { AlertTriangle, ArrowRight, Lock, Sparkles } from "lucide-vue-next";
import type { ImportColumn } from "~/types/import";
import type { VolunteerImportField } from "~/types/volunteerImport";
import { fieldOptions, missingRequired } from "~/utils/volunteerImport";

// Which spreadsheet column fills which volunteer field. One row per column: the header,
// a few sample values, and a select ("Aktarma" = the column is ignored).
const props = defineProps<{
  columns: ImportColumn[];
  fields: VolunteerImportField[];
  modelValue: (string | null)[];
  fileName: string;
  rowCount: number;
}>();
const emit = defineEmits<{ "update:modelValue": [value: (string | null)[]] }>();

const { t } = useI18n();
const missing = computed(() => missingRequired(props.modelValue));
const mappedCount = computed(() => props.modelValue.filter(Boolean).length);

function setField(index: number, value: string) {
  const next = [...props.modelValue];
  next[index] = value || null;
  emit("update:modelValue", next);
}
</script>

<template>
  <div class="space-y-3" data-testid="import-mapping">
    <p class="text-sm text-slate-600">
      {{ t("volunteerImport.mapping.intro", { file: fileName, rows: rowCount, mapped: mappedCount, total: columns.length }) }}
    </p>

    <p
      v-if="missing.length"
      class="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900"
      role="alert"
      data-testid="import-missing"
    >
      <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      {{ t("volunteerImport.mapping.missing", { fields: missing.map((key) => t(`volunteerImport.fields.${key}`)).join(", ") }) }}
    </p>

    <ul class="divide-y divide-slate-100 rounded-xl border border-slate-200">
      <li
        v-for="column in columns"
        :key="column.index"
        class="grid gap-2 px-3 py-2.5 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,14rem)] md:items-center"
        :data-testid="`import-column-${column.index}`"
      >
        <div class="min-w-0">
          <p class="flex items-center gap-1.5 truncate text-sm font-medium text-slate-900">
            {{ column.header || t("volunteerImport.mapping.untitled", { n: column.index + 1 }) }}
            <template v-if="column.auto && modelValue[column.index] === column.field">
              <Sparkles class="size-3.5 shrink-0 text-primary-600" aria-hidden="true" />
              <span class="sr-only">{{ t("volunteerImport.mapping.auto") }}</span>
            </template>
          </p>
          <p v-if="column.samples_hidden" class="flex items-center gap-1 text-xs text-slate-500">
            <Lock class="size-3" aria-hidden="true" /> {{ t("volunteerImport.mapping.samplesHidden") }}
          </p>
          <p v-else class="truncate text-xs text-slate-500">
            {{ column.samples.join(" · ") || t("volunteerImport.mapping.noSamples") }}
          </p>
        </div>
        <ArrowRight class="hidden size-4 text-slate-400 md:block" aria-hidden="true" />
        <UiSelect
          :model-value="modelValue[column.index] ?? ''"
          :options="fieldOptions(fields, modelValue, column.index, t)"
          :placeholder="t('volunteerImport.mapping.ignore')"
          :aria-label="t('volunteerImport.mapping.fieldFor', { column: column.header || column.index + 1 })"
          :class="modelValue[column.index] ? undefined : 'text-slate-500'"
          @update:model-value="setField(column.index, $event)"
        />
      </li>
    </ul>
    <p class="text-xs text-muted-foreground">{{ t("volunteerImport.mapping.hint") }}</p>
  </div>
</template>
