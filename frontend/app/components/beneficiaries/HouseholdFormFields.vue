<script setup lang="ts">
import { INCOME, SHELTER, type HouseholdFormState } from "~/utils/beneficiaryForm";

/**
 * The fields of a household in three sections — the applicant, the address, the household — for the full
 * page `/beneficiaries/new?kind=household` and the edit modal.
 */
const props = defineProps<{
  form: HouseholdFormState;
  /** Said under the fields the server blanked for this role; those fields are then locked (the server refuses them). */
  hiddenHint?: string;
  /** The head's name error, after a save with it empty. */
  headError?: string;
}>();

const { t } = useI18n();
// The parent's reactive state: the fields write into it directly.
const f = props.form;
// A record shown with its sensitive values withheld: the role can neither see nor change them (403 on save).
const locked = computed(() => !!props.hiddenHint);
</script>

<template>
  <div class="space-y-v2-24">
    <UiSection :title="t('beneficiaries.formSections.applicant')" flush>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.head')" required :error="headError"><UiInput v-model="f.head_name" autocomplete="off" /></UiFormField>
        <UiFormField :label="t('beneficiaries.phone')" :hint="hiddenHint"><UiInput v-model="f.phone" type="tel" autocomplete="off" :disabled="locked" /></UiFormField>
      </div>
    </UiSection>

    <UiSection :title="t('beneficiaries.formSections.address')">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.country')"><UiInput v-model="f.country" autocomplete="off" /></UiFormField>
        <UiFormField :label="t('settings.city')"><UiInput v-model="f.city" autocomplete="off" /></UiFormField>
        <UiFormField :label="t('beneficiaries.district')"><UiInput v-model="f.district" autocomplete="off" /></UiFormField>
        <UiFormField :label="t('beneficiaries.community')"><UiInput v-model="f.community" /></UiFormField>
        <UiFormField :label="t('beneficiaries.address')" :hint="hiddenHint" class="sm:col-span-2">
          <UiTextarea v-model="f.address" :rows="2" :disabled="locked" />
        </UiFormField>
      </div>
    </UiSection>

    <UiSection :title="t('beneficiaries.formSections.household')">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.familySize')"><UiInput v-model="f.family_size" type="number" inputmode="numeric" /></UiFormField>
        <UiFormField :label="t('beneficiaries.incomeLevel')" :hint="hiddenHint">
          <select v-model="f.income_level" class="ui-select" :disabled="locked">
            <option value="">—</option>
            <option v-for="x in INCOME" :key="x" :value="x">{{ t(`beneficiaries.inc_${x}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('beneficiaries.shelterType')">
          <select v-model="f.shelter_type" class="ui-select">
            <option value="">—</option>
            <option v-for="x in SHELTER" :key="x" :value="x">{{ t(`beneficiaries.sh_${x}`) }}</option>
          </select>
        </UiFormField>
      </div>
      <div class="mt-v2-12 flex flex-wrap gap-v2-16">
        <label class="flex items-center gap-2 text-v2-body-sm">
          <input v-model="f.female_headed" type="checkbox" /> {{ t("beneficiaries.femaleHeaded") }}
        </label>
        <label class="flex items-center gap-2 text-v2-body-sm">
          <input v-model="f.is_refugee" type="checkbox" /> {{ t("beneficiaries.refugee") }}
        </label>
      </div>
    </UiSection>
  </div>
</template>
