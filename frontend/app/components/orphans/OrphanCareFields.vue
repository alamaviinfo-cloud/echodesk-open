<script setup lang="ts">
import type { OrphanFileInput } from "~/types/orphans";
import { CAREGIVER_WORK, LEGAL_REPRESENTATIVES, LIVES_WITH, choiceOptions } from "~/utils/orphans";

// Who the child lives with and who looks after them; `full` adds the caregiver's birth year and work (their health
// is a health field: `OrphanHealthForm`).
defineProps<{ full?: boolean }>();
const form = defineModel<OrphanFileInput>("form", { required: true });

const { t } = useI18n();
const text = (name: keyof OrphanFileInput) => (form.value[name] ?? "") as string;
function set(name: keyof OrphanFileInput, value: string) {
  (form.value as Record<string, unknown>)[name] = value;
}
function setYear(value: string) {
  const year = Number.parseInt(value, 10);
  form.value.caregiver_birth_year = Number.isFinite(year) ? year : null;
}
</script>

<template>
  <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="orphan-care-fields">
    <UiFormField :label="t('orphans.fields.lives_with')">
      <UiSelect :model-value="text('lives_with')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.livesWith', LIVES_WITH)" @update:model-value="set('lives_with', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.legal_representative')" :hint="t('orphans.care.legalRepHint')">
      <UiSelect :model-value="text('legal_representative')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.legalRep', LEGAL_REPRESENTATIVES)" @update:model-value="set('legal_representative', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.caregiver_name')">
      <UiInput :model-value="text('caregiver_name')" maxlength="200" @update:model-value="set('caregiver_name', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.caregiver_relation')" :hint="t('orphans.care.relationHint')">
      <UiInput :model-value="text('caregiver_relation')" maxlength="80" @update:model-value="set('caregiver_relation', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.caregiver_phone')">
      <UiInput type="tel" :model-value="text('caregiver_phone')" maxlength="50" @update:model-value="set('caregiver_phone', $event)" />
    </UiFormField>
    <template v-if="full">
      <UiFormField :label="t('orphans.fields.caregiver_birth_year')">
        <UiInput type="number" inputmode="numeric" :model-value="form.caregiver_birth_year ?? ''" min="1900" max="2100" @update:model-value="setYear" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.caregiver_work')">
        <UiSelect :model-value="text('caregiver_work')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.work', CAREGIVER_WORK)" @update:model-value="set('caregiver_work', $event)" />
      </UiFormField>
    </template>
  </div>
</template>
