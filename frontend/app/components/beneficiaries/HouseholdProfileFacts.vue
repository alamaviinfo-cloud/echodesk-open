<script setup lang="ts">
import { computed } from "vue";
import type { BeneficiaryHousehold } from "~/types";
import type { FieldSaver } from "~/composables/useRecordFieldSave";
import RecordFact from "~/components/record/RecordFact.vue";
import { INCOME, SHELTER } from "~/utils/beneficiaryForm";

/**
 * A household's facts on its Summary tab, each editable in place for people with `beneficiaries.edit`.
 * A sensitive value the server hid (`sensitive_hidden`, no `view_sensitive`: phone, e-mail, address, income level,
 * notes) stays hidden and is never offered for editing: the server refuses the write and nobody saw the value.
 */
const props = defineProps<{ household: BeneficiaryHousehold; canEdit: boolean; saveField?: FieldSaver }>();

// Literal class names, so the Tailwind scan finds them: a fact is a quiet label beside its value.
const ROW = "flex items-baseline gap-v2-16 border-b border-v2-border py-v2-12";
const TERM = "w-32 shrink-0 text-v2-body-sm text-v2-muted";
const VALUE = "min-w-0 text-v2-body text-v2-strong";
const common = { rowClass: ROW, termClass: TERM, valueClass: VALUE };

const { t } = useI18n();
const h = computed(() => props.household);
const hidden = computed(() => !!h.value.sensitive_hidden);
const editable = computed(() => props.canEdit && !!props.saveField);
const editableSensitive = computed(() => editable.value && !hidden.value);

const choices = (prefix: string, values: readonly string[]) => [
  { value: "", label: "—" },
  ...values.map((value) => ({ value, label: t(`beneficiaries.${prefix}_${value}`) })),
];
const yesNo = computed(() => [{ value: "true", label: t("common.yes") }, { value: "false", label: t("common.no") }]);
const choiceLabel = (prefix: string, value?: string | null) => (value ? t(`beneficiaries.${prefix}_${value}`) : "—");

function saver(field: string, label: string, kind: "text" | "number" | "flag" = "text") {
  return (value: string) => {
    const sent = kind === "number" ? (value.trim() ? Number(value) : null) : kind === "flag" ? value === "true" : value;
    if (kind === "number" && sent !== null && (!Number.isInteger(sent) || (sent as number) < 0)) return Promise.resolve(t("beneficiaries.householdRecord.wholeNumber"));
    return props.saveField!(field, sent, label);
  };
}
</script>

<template>
  <dl class="grid grid-cols-1 gap-x-v2-32 sm:grid-cols-2" data-testid="household-facts">
    <RecordFact v-bind="common" :label="t('beneficiaries.head')" :display="h.head_name" :value="h.head_name" required :editable="editable" :save="saver('head_name', t('beneficiaries.head'))" />
    <RecordFact v-bind="common" :label="t('beneficiaries.phone')" :display="h.phone" :value="h.phone" type="tel" :editable="editableSensitive" :save="saver('phone', t('beneficiaries.phone'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
    <RecordFact v-bind="common" :label="t('beneficiaries.householdRecord.email')" :display="h.email" :value="h.email" :editable="editableSensitive" :save="saver('email', t('beneficiaries.householdRecord.email'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
    <RecordFact v-bind="common" :label="t('beneficiaries.familySize')" :display="h.family_size != null ? String(h.family_size) : '—'" :value="h.family_size != null ? String(h.family_size) : ''" :editable="editable" :save="saver('family_size', t('beneficiaries.familySize'), 'number')" />
    <RecordFact v-bind="common" :label="t('beneficiaries.incomeLevel')" :display="choiceLabel('inc', h.income_level)" :value="h.income_level ?? ''" type="select" :options="choices('inc', INCOME)" :editable="editableSensitive" :save="saver('income_level', t('beneficiaries.incomeLevel'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
    <RecordFact v-bind="common" :label="t('beneficiaries.shelterType')" :display="choiceLabel('sh', h.shelter_type)" :value="h.shelter_type ?? ''" type="select" :options="choices('sh', SHELTER)" :editable="editable" :save="saver('shelter_type', t('beneficiaries.shelterType'))" />
    <RecordFact v-bind="common" :label="t('beneficiaries.femaleHeaded')" :display="h.female_headed ? t('common.yes') : t('common.no')" :value="String(!!h.female_headed)" type="select" :options="yesNo" :editable="editable" :save="saver('female_headed', t('beneficiaries.femaleHeaded'), 'flag')" />
    <RecordFact v-bind="common" :label="t('beneficiaries.refugee')" :display="h.is_refugee ? t('common.yes') : t('common.no')" :value="String(h.is_refugee)" type="select" :options="yesNo" :editable="editable" :save="saver('is_refugee', t('beneficiaries.refugee'), 'flag')" />
    <RecordFact v-bind="common" :label="t('beneficiaries.householdRecord.country')" :display="h.country" :value="h.country" :editable="editable" :save="saver('country', t('beneficiaries.householdRecord.country'))" />
    <RecordFact v-bind="common" :label="t('settings.city')" :display="h.city" :value="h.city" :editable="editable" :save="saver('city', t('settings.city'))" />
    <RecordFact v-bind="common" :label="t('beneficiaries.district')" :display="h.district" :value="h.district" :editable="editable" :save="saver('district', t('beneficiaries.district'))" />
    <RecordFact v-bind="common" :label="t('beneficiaries.community')" :display="h.community" :value="h.community" :editable="editable" :save="saver('community', t('beneficiaries.community'))" />
    <RecordFact v-bind="common" class="sm:col-span-2" :label="t('beneficiaries.householdRecord.address')" :display="h.address" :value="h.address" type="textarea" :editable="editableSensitive" :save="saver('address', t('beneficiaries.householdRecord.address'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
    <RecordFact v-bind="common" class="sm:col-span-2" :label="t('beneficiaries.notes')" :display="h.notes" :value="h.notes" type="textarea" :editable="editableSensitive" :save="saver('notes', t('beneficiaries.notes'))">
      <UiHiddenValue v-if="hidden" />
    </RecordFact>
  </dl>
</template>
