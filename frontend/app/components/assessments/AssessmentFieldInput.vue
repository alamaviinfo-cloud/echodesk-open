<script setup lang="ts">
import { computed } from "vue";
import type { FieldDef } from "~/utils/assessments/choices";
import type { FormValue } from "~/utils/assessments/form";
import AssessmentChoiceChips from "~/components/assessments/AssessmentChoiceChips.vue";

/** One question of the assessment, by its kind: chips for choices, yes/no chips, numbers, dates, text. */
const props = defineProps<{ def: FieldDef; modelValue: FormValue; error?: string }>();
const emit = defineEmits<{ "update:modelValue": [value: FormValue] }>();
const { t } = useI18n();
const label = computed(() => t(`assessments.fields.${props.def.key}`));
const hint = computed(() => (props.def.key === "document_number" ? t("assessments.form.documentHint") : undefined));
const textValue = computed(() => (typeof props.modelValue === "string" ? props.modelValue : ""));
const set = (value: FormValue) => emit("update:modelValue", value);
</script>

<template>
  <UiFormField :label="label" :error="error" :hint="hint" :class="def.kind === 'textarea' || def.wide ? 'sm:col-span-2' : undefined">
    <AssessmentChoiceChips
      v-if="def.kind === 'single' || def.kind === 'multi'"
      :model-value="Array.isArray(modelValue) ? modelValue : textValue"
      :set="def.choices!"
      :multiple="def.kind === 'multi'"
      @update:model-value="set"
    />
    <div v-else-if="def.kind === 'bool'" class="flex flex-wrap gap-v2-8">
      <label
        v-for="answer in [true, false]"
        :key="String(answer)"
        class="inline-flex min-h-11 cursor-pointer items-center rounded-full border border-v2-border bg-v2-surface px-v2-12 text-sm has-[:checked]:border-v2-brand has-[:checked]:bg-v2-brand-soft has-[:checked]:font-medium has-[:checked]:text-v2-brand-text has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring"
      >
        <input type="radio" class="sr-only" :name="`bool-${def.key}`" :aria-label="t(answer ? 'assessments.yes' : 'assessments.no')" :checked="modelValue === answer" @change="set(answer)">
        {{ t(answer ? "assessments.yes" : "assessments.no") }}
      </label>
    </div>
    <UiNumberInput
      :grouping="!def.key.endsWith('_year')"
      v-else-if="def.kind === 'int' || def.kind === 'money'"
      :model-value="textValue || null"
      :decimals="def.kind === 'money' ? 2 : 0"
      :pad-decimals="def.kind === 'money'"
      class="max-w-[12rem]"
      @update:model-value="set($event ?? '')"
    />
    <UiInput v-else-if="def.kind === 'date'" :model-value="textValue" type="date" class="max-w-[12rem]" @update:model-value="set(String($event ?? ''))" />
    <UiTextarea v-else-if="def.kind === 'textarea'" :model-value="textValue" :rows="4" @update:model-value="set(String($event ?? ''))" />
    <UiInput v-else :model-value="textValue" autocomplete="off" @update:model-value="set(String($event ?? ''))" />
  </UiFormField>
</template>
