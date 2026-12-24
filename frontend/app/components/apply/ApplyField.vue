<script setup lang="ts">
import type { ApplyAnswer, PublicApplicationField } from "~/types/applications";
import { optionChoices } from "~/utils/apply";
import ApplyChoice from "~/components/apply/ApplyChoice.vue";
import ApplyFileInput from "~/components/apply/ApplyFileInput.vue";

// One question on the public application form: big inputs, the right phone keyboard and autofill.
const props = defineProps<{
  field: PublicApplicationField;
  modelValue?: ApplyAnswer;
  error?: string;
  maxFileMb?: number;
  disabled?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: ApplyAnswer] }>();

const { t } = useI18n();

const AUTOCOMPLETE: Record<string, string> = {
  first_name: "given-name", last_name: "family-name", email: "email", phone: "tel", date_of_birth: "bday",
  city: "address-level2", district: "address-level3", address: "street-address",
};

const text = computed(() => (typeof props.modelValue === "string" ? props.modelValue : ""));
const inputAttrs = computed(() => {
  const autocomplete = AUTOCOMPLETE[props.field.maps_to] ?? "off";
  switch (props.field.field_type) {
    case "email":
      return { type: "email", inputmode: "email", autocomplete, autocapitalize: "off", spellcheck: "false" };
    case "phone":
      return { type: "tel", inputmode: "tel", autocomplete };
    case "number":
      return { type: "text", inputmode: "numeric", autocomplete: "off" };
    case "date":
      return { type: "date", autocomplete };
    default:
      return { type: "text", autocomplete, autocapitalize: props.field.maps_to.endsWith("name") ? "words" : "sentences" };
  }
});
const options = computed(() => optionChoices(props.field, t));
const yesNo = computed(() => [
  { value: "yes", label: t("apply.yes") },
  { value: "no", label: t("apply.no") },
]);
const yesNoValue = computed(() => (props.modelValue === true ? "yes" : props.modelValue === false ? "no" : ""));
</script>

<template>
  <UiFormField
    :label="field.label"
    :required="field.required"
    :hint="field.help_text || undefined"
    :error="error ? t(error, { mb: maxFileMb }) : undefined"
    :data-field="field.id"
  >
    <UiTextarea
      v-if="field.field_type === 'long_text'"
      :model-value="text"
      :rows="4"
      :disabled="disabled"
      class="text-base sm:text-base"
      @update:model-value="emit('update:modelValue', $event)"
    />
    <ApplyChoice
      v-else-if="field.field_type === 'select' || field.field_type === 'multi_select'"
      :options="options"
      :multiple="field.field_type === 'multi_select'"
      :model-value="field.field_type === 'multi_select' ? (Array.isArray(modelValue) ? (modelValue as string[]) : []) : text"
      :name="field.id"
      :disabled="disabled"
      @update:model-value="emit('update:modelValue', $event)"
    />
    <ApplyChoice
      v-else-if="field.field_type === 'yes_no'"
      :options="yesNo"
      :model-value="yesNoValue"
      :name="field.id"
      :disabled="disabled"
      inline
      @update:model-value="emit('update:modelValue', $event === 'yes')"
    />
    <ApplyFileInput
      v-else-if="field.field_type === 'file'"
      :model-value="Array.isArray(modelValue) ? (modelValue as File[]) : []"
      :disabled="disabled"
      @update:model-value="emit('update:modelValue', $event)"
    />
    <UiInput
      v-else
      v-bind="inputAttrs"
      :model-value="text"
      :disabled="disabled"
      class="h-12 text-base sm:text-base"
      @update:model-value="emit('update:modelValue', $event)"
    />
  </UiFormField>
</template>
