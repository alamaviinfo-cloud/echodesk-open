<script setup lang="ts">
import type { BeneficiaryHousehold } from "~/types";
import { DOC_TYPES, GENDERS, MARITAL, STATUSES, VULNS, type BeneficiaryFormState } from "~/utils/beneficiaryForm";

/**
 * The fields of a beneficiary (birey) in three sections, for the full page `/beneficiaries/new` (each section is a
 * part of the form's index there) and the edit modal. The parent owns the state and the save.
 */
const props = defineProps<{
  form: BeneficiaryFormState;
  households: BeneficiaryHousehold[];
  /** Editing: the status changes through its own transition, so the field is left out. */
  isEdit?: boolean;
  /** Said under the fields the server blanked for this role; those fields are then locked (the server refuses them). */
  hiddenHint?: string;
  /** The first name's error, after a save with it empty. */
  nameError?: string;
}>();

const { t } = useI18n();
// The parent's reactive state: the fields write into it directly.
const f = props.form;
// A record shown with its sensitive values withheld: the role can neither see nor change them (403 on save).
const locked = computed(() => !!props.hiddenHint);
</script>

<template>
  <div class="space-y-v2-24">
    <UiSection :title="t('beneficiaries.formSections.identity')" flush>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('common.name')" required :error="nameError"><UiInput v-model="f.first_name" autocomplete="given-name" /></UiFormField>
        <UiFormField :label="t('beneficiaries.lastName')"><UiInput v-model="f.last_name" autocomplete="family-name" /></UiFormField>
        <slot name="same-name" />
        <UiFormField :label="t('beneficiaries.gender')">
          <select v-model="f.gender" class="ui-select">
            <option value="">—</option>
            <option v-for="g in GENDERS" :key="g" :value="g">{{ t(`beneficiaries.g_${g}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('beneficiaries.dob')"><UiInput v-model="f.date_of_birth" type="date" /></UiFormField>
        <UiFormField :label="t('beneficiaries.maritalStatus')">
          <select v-model="f.marital_status" class="ui-select">
            <option value="">—</option>
            <option v-for="m in MARITAL" :key="m" :value="m">{{ t(`beneficiaries.ms_${m}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('beneficiaries.language')"><UiInput v-model="f.language" /></UiFormField>
      </div>
    </UiSection>

    <UiSection :title="t('beneficiaries.formSections.contact')">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.documentType')">
          <select v-model="f.document_type" class="ui-select">
            <option value="">—</option>
            <option v-for="d in DOC_TYPES" :key="d" :value="d">{{ t(`beneficiaries.doc_${d}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('beneficiaries.nationalId')" :hint="hiddenHint"><UiInput v-model="f.national_id_number" autocomplete="off" :disabled="locked" /></UiFormField>
        <UiFormField :label="t('beneficiaries.phone')" :hint="hiddenHint"><UiInput v-model="f.phone" type="tel" autocomplete="off" :disabled="locked" /></UiFormField>
        <UiFormField :label="t('beneficiaries.community')"><UiInput v-model="f.community" /></UiFormField>
      </div>
      <slot name="duplicate" />
    </UiSection>

    <UiSection :title="t('beneficiaries.formSections.situation')">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.vulnerability')" :hint="hiddenHint">
          <select v-model="f.vulnerability" class="ui-select" :disabled="locked">
            <option v-for="v in VULNS" :key="v" :value="v">{{ v === 'none' ? '—' : t(`beneficiaries.vuln_${v}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField v-if="f.vulnerability === 'disabled'" :label="t('beneficiaries.disabilityType')">
          <UiInput v-model="f.disability_type" :disabled="locked" />
        </UiFormField>
        <UiFormField v-if="!isEdit" :label="t('beneficiaries.status')">
          <select v-model="f.status" class="ui-select">
            <option v-for="s in STATUSES" :key="s" :value="s">{{ t(`beneficiaries.st_${s}`) }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('beneficiaries.household')">
          <select v-model="f.household_id" class="ui-select" data-testid="beneficiary-household">
            <option value="">—</option>
            <option v-for="h in households" :key="h.id" :value="h.id">{{ h.code }} — {{ h.head_name }}</option>
          </select>
        </UiFormField>
        <UiFormField :label="t('beneficiaries.notes')" :hint="hiddenHint" class="sm:col-span-2">
          <UiTextarea v-model="f.notes" :rows="3" :disabled="locked" />
        </UiFormField>
      </div>
    </UiSection>
  </div>
</template>
