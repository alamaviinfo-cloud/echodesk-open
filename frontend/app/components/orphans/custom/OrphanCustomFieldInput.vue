<script setup lang="ts">
import { computed } from "vue";
import type { OrphanCustomField } from "~/types/orphans";
import { TEXT_MAX, type DraftValue } from "~/utils/orphanCustomFields";

// One input for one of the organization's fields, by its type.
const props = defineProps<{ field: OrphanCustomField; modelValue?: DraftValue }>();
const emit = defineEmits<{ "update:modelValue": [value: DraftValue] }>();
const { t } = useI18n();

const text = computed(() => (typeof props.modelValue === "string" ? props.modelValue : ""));
const list = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const options = computed(() => props.field.options.map((value) => ({ value, label: value })));
const yesNo = computed(() => [
  { value: "true", label: t("common.yes") },
  { value: "false", label: t("common.no") },
]);
const yesNoValue = computed(() => (props.modelValue === true ? "true" : props.modelValue === false ? "false" : ""));
const setYesNo = (value: string | number | null) => emit("update:modelValue", value === "true" ? true : value === "false" ? false : null);
</script>

<template>
  <UiFormField :label="field.label" :hint="field.help_text || undefined" :required="field.required" :class="field.field_type === 'long_text' || field.field_type === 'multi_select' ? 'sm:col-span-2' : ''">
    <UiTextarea v-if="field.field_type === 'long_text'" :model-value="text" :rows="3" :maxlength="TEXT_MAX.long_text" :data-testid="`custom-input-${field.key}`" @update:model-value="emit('update:modelValue', $event)" />
    <UiInput v-else-if="field.field_type === 'number'" type="number" inputmode="decimal" :model-value="text" :data-testid="`custom-input-${field.key}`" @update:model-value="emit('update:modelValue', String($event ?? ''))" />
    <UiInput v-else-if="field.field_type === 'date'" type="date" :model-value="text" :data-testid="`custom-input-${field.key}`" @update:model-value="emit('update:modelValue', String($event ?? ''))" />
    <UiSelect v-else-if="field.field_type === 'select'" :model-value="text" :options="options" :placeholder="t('orphanFields.input.none')" :data-testid="`custom-input-${field.key}`" @update:model-value="emit('update:modelValue', String($event ?? ''))" />
    <UiSelect v-else-if="field.field_type === 'yes_no'" :model-value="yesNoValue" :options="yesNo" :placeholder="t('orphanFields.input.none')" :data-testid="`custom-input-${field.key}`" @update:model-value="setYesNo" />
    <UiCheckboxGroup v-else-if="field.field_type === 'multi_select'" :model-value="list" :options="options" :data-testid="`custom-input-${field.key}`" @update:model-value="emit('update:modelValue', $event)" />
    <UiInput v-else :model-value="text" :maxlength="TEXT_MAX.text" :data-testid="`custom-input-${field.key}`" @update:model-value="emit('update:modelValue', String($event ?? ''))" />
  </UiFormField>
</template>
