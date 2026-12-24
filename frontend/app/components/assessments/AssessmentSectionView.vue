<script setup lang="ts">
import { computed } from "vue";
import type { AssessmentDetail } from "~/types/assessments";
import { fieldShown, sectionHidden, type FieldDef, type SectionDef } from "~/utils/assessments/choices";
import AssessmentDocumentReveal from "~/components/assessments/AssessmentDocumentReveal.vue";

/** One section of a saved version, read-only; a level this viewer may not see reads "hidden", never as empty. */
const props = defineProps<{ section: SectionDef; detail: AssessmentDetail }>();
const { t } = useI18n();
const fmt = useFormat();
const charity = useCharity();
const hidden = computed(() => sectionHidden(props.section, props.detail.hidden));
const values = computed(() => props.detail as unknown as Record<string, unknown>);
const shown = computed(() => props.section.fields.filter((def) => fieldShown(def, values.value)));

function display(def: FieldDef): string {
  const value = values.value[def.key];
  if (value === null || value === undefined || value === "" || (Array.isArray(value) && !value.length)) return "—";
  switch (def.kind) {
    case "single":
      return t(`assessments.choices.${def.choices}.${value}`);
    case "multi":
      return (value as string[]).map((key) => t(`assessments.choices.${def.choices}.${key}`)).join(", ");
    case "bool":
      return t(value ? "assessments.yes" : "assessments.no");
    case "int":
      // A year is written without a thousands separator.
      return def.key.endsWith("_year") ? String(value) : fmt.number(value as number);
    case "money":
      return fmt.money(value as string, charity.current.value?.base_currency_code ?? null);
    case "date":
      return fmt.date(value as string);
    default:
      return String(value);
  }
}
</script>

<template>
  <p v-if="hidden" class="text-sm" :data-testid="`assessment-hidden-${section.key}`">
    <UiHiddenValue :label="t(`assessments.detail.hidden.${section.level}`)" />
  </p>
  <dl v-else class="grid gap-x-v2-24 gap-y-v2-12 sm:grid-cols-2">
    <div v-for="def in shown" :key="def.key" :class="{ 'sm:col-span-2': def.kind === 'textarea' || def.wide }">
      <dt class="text-xs text-v2-muted">{{ t(`assessments.fields.${def.key}`) }}</dt>
      <dd class="whitespace-pre-line text-sm" :class="{ 'tabular-nums': def.kind === 'int' || def.kind === 'money' }">
        <AssessmentDocumentReveal v-if="def.key === 'document_number' && detail.document_number" :assessment-id="detail.id" :masked="detail.document_number" />
        <template v-else>{{ display(def) }}</template>
      </dd>
    </div>
  </dl>
</template>
