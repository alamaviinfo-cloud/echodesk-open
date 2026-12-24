<script setup lang="ts">
import { computed } from "vue";
import type { QuickAidDraft } from "~/utils/quickAid";

/**
 * What was handed over, on the desktop form: the same draft (`QuickAidDraft`) and the same
 * fields as the quick flow's aid step (type, how many, value, note), laid out for a dialog, plus the day.
 */
const props = defineProps<{
  form: QuickAidDraft;
  aidTypes: readonly string[];
  currencyCode?: string | null;
}>();
const date = defineModel<string>("date", { required: true });

const { t } = useI18n();
const aidOptions = computed(() => props.aidTypes.map((a) => ({ value: a, label: t(`beneficiaries.aid_${a}`) })));
const quantity = computed({
  get: () => String(props.form.quantity),
  set: (value: string | null) => {
    // The draft is the caller's reactive object: the field writes into it like every other field here.
    // eslint-disable-next-line vue/no-mutating-props
    props.form.quantity = Math.max(1, Number(value) || 1);
  },
});
const valueLabel = computed(() =>
  props.currencyCode ? t("quick.aid.valueWithCurrency", { currency: props.currencyCode }) : t("quick.aid.value"),
);
</script>

<template>
  <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
    <UiFormField :label="t('beneficiaries.aidType')">
      <UiSelect v-model="form.aidType" :options="aidOptions" data-testid="distribution-aid-type" />
    </UiFormField>
    <UiFormField :label="t('beneficiaries.date')"><UiInput v-model="date" type="date" /></UiFormField>
    <UiFormField :label="t('beneficiaries.quantity')">
      <UiNumberInput v-model="quantity" :decimals="0" data-testid="distribution-quantity" />
    </UiFormField>
    <UiFormField :label="t('beneficiaries.unit')"><UiInput v-model="form.unit" :placeholder="t('beneficiaries.unitPlaceholder')" /></UiFormField>
    <UiFormField :label="valueLabel" :hint="t('quick.aid.valueHint')">
      <UiNumberInput v-model="form.value" data-testid="distribution-value" />
    </UiFormField>
    <UiFormField :label="t('quick.aid.note')">
      <UiInput v-model="form.note" data-testid="distribution-note" />
    </UiFormField>
  </div>
</template>
