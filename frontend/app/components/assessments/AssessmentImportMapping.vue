<script setup lang="ts">
import { computed } from "vue";
import { Lock, Sparkles } from "lucide-vue-next";
import type { ImportColumn, ImportFieldInfo } from "~/types/import";
import { importFieldLabelKey } from "~/utils/assessments/importFields";

/** Which column fills which field: the server's guess, changeable per column ("Aktarma" leaves it out). */
const props = defineProps<{ columns: ImportColumn[]; fields: ImportFieldInfo[]; modelValue: (string | null)[] }>();
const emit = defineEmits<{ "update:modelValue": [value: (string | null)[]] }>();
const { t } = useI18n();

const labelOf = (key: string) => {
  const labelKey = importFieldLabelKey(key);
  return labelKey ? t(labelKey) : key;
};
/** A field may fill one column only: the ones other columns took are not offered again. */
const optionsFor = (index: number) => {
  const taken = new Set(props.modelValue.filter((key, i) => key && i !== index));
  return props.fields
    .filter((field) => !taken.has(field.key))
    .map((field) => ({ value: field.key, label: field.required ? `${labelOf(field.key)} *` : labelOf(field.key) }))
    .sort((a, b) => a.label.localeCompare(b.label));
};
const mapped = computed(() => props.modelValue.filter(Boolean).length);

function set(index: number, value: string) {
  const next = [...props.modelValue];
  next[index] = value || null;
  emit("update:modelValue", next);
}
</script>

<template>
  <UiSection :title="t('assessments.import.mapping')" :description="t('assessments.import.mappingHint', { mapped, total: columns.length })" :level="3">
    <ul class="divide-y divide-border rounded-v2-md border border-v2-border" data-testid="import-mapping">
      <li v-for="column in columns" :key="column.index" class="grid gap-v2-8 px-v2-12 py-v2-8 md:grid-cols-[minmax(0,1fr)_minmax(0,16rem)] md:items-center">
        <div class="min-w-0">
          <p class="flex items-center gap-v2-4 truncate text-sm font-medium">
            {{ column.header || t("assessments.import.untitled", { n: column.index + 1 }) }}
            <Sparkles v-if="column.auto && modelValue[column.index] === column.field" class="size-3.5 shrink-0 text-v2-brand-text" :aria-label="t('assessments.import.auto')" />
          </p>
          <p v-if="column.samples_hidden" class="flex items-center gap-v2-4 text-xs text-v2-muted"><Lock class="size-3" aria-hidden="true" /> {{ t("assessments.import.samplesHidden") }}</p>
          <p v-else class="truncate text-xs text-v2-muted">{{ column.samples.join(" · ") || "—" }}</p>
        </div>
        <UiSelect
          :model-value="modelValue[column.index] ?? ''"
          :options="optionsFor(column.index)"
          :placeholder="t('assessments.import.ignore')"
          :aria-label="t('assessments.import.fieldFor', { column: column.header || column.index + 1 })"
          @update:model-value="set(column.index, String($event ?? ''))"
        />
      </li>
    </ul>
  </UiSection>
</template>
