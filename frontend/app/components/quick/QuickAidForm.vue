<script setup lang="ts">
import { computed } from "vue";
import { ChevronDown } from "lucide-vue-next";
import type { QuickAidDraft } from "~/utils/quickAid";

/** Step 2 of the distribution flow: type tiles, how many, and (folded away) value and note. */
const props = defineProps<{
  form: QuickAidDraft;
  currencyCode?: string | null;
}>();

const { t } = useI18n();
const valueLabel = computed(() =>
  props.currencyCode ? t("quick.aid.valueWithCurrency", { currency: props.currencyCode }) : t("quick.aid.value"),
);
</script>

<template>
  <div class="space-y-5">
    <QuickAidTypeTiles v-model="form.aidType" />

    <div class="grid grid-cols-1 gap-3 min-[400px]:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <QuickStepper v-model="form.quantity" :label="t('beneficiaries.quantity')" />
      <UiFormField :label="t('beneficiaries.unit')">
        <UiInput
          v-model="form.unit"
          class="h-14 text-base"
          :placeholder="t('quick.aid.unitPlaceholder')"
          autocomplete="off"
          enterkeyhint="done"
          data-testid="quick-aid-unit"
        />
      </UiFormField>
    </div>

    <details class="group rounded-xl border border-border bg-card" :open="!!(form.value || form.note) || undefined">
      <summary class="flex min-h-12 cursor-pointer list-none items-center justify-between gap-2 px-4 text-sm font-medium text-slate-700 [&::-webkit-details-marker]:hidden">
        {{ t("quick.aid.more") }}
        <ChevronDown class="size-5 text-slate-400 transition-transform duration-150 group-open:rotate-180" aria-hidden="true" />
      </summary>
      <div class="space-y-3 border-t border-border p-4">
        <UiFormField :label="valueLabel" :hint="t('quick.aid.valueHint')">
          <UiNumberInput v-model="form.value" class="h-12" data-testid="quick-aid-value" />
        </UiFormField>
        <UiFormField :label="t('quick.aid.note')">
          <UiTextarea v-model="form.note" :rows="2" data-testid="quick-aid-note" />
        </UiFormField>
      </div>
    </details>
  </div>
</template>
