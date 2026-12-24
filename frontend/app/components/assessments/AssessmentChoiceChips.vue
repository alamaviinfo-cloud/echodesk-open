<script setup lang="ts">
import { computed, useId } from "vue";
import { CHOICES, type ChoiceSet } from "~/utils/assessments/choices";

/**
 * A choice field as tappable chips over real radios / checkboxes (so `UiFormField` labels them as a group).
 * One choice: tapping the chosen chip again clears it (every question may stay unanswered). Each control names
 * itself with its chip's words (`aria-label`), never its code.
 */
const props = defineProps<{ modelValue: string | string[]; set: ChoiceSet; multiple?: boolean; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: string | string[]] }>();
const { t } = useI18n();
const name = useId();
const options = computed(() => CHOICES[props.set].map((key) => ({ key, label: t(`assessments.choices.${props.set}.${key}`) })));
const chosen = (key: string) => (Array.isArray(props.modelValue) ? props.modelValue.includes(key) : props.modelValue === key);

function pick(key: string) {
  if (props.multiple) {
    const list = Array.isArray(props.modelValue) ? props.modelValue : [];
    emit("update:modelValue", list.includes(key) ? list.filter((k) => k !== key) : [...list, key]);
  } else emit("update:modelValue", props.modelValue === key ? "" : key);
}
</script>

<template>
  <div class="flex flex-wrap gap-v2-8">
    <label
      v-for="option in options"
      :key="option.key"
      class="inline-flex min-h-11 cursor-pointer items-center rounded-full border border-v2-border bg-v2-surface px-v2-12 text-sm text-v2-text transition-colors duration-150 has-[:checked]:border-v2-brand has-[:checked]:bg-v2-brand-soft has-[:checked]:font-medium has-[:checked]:text-v2-brand-text has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring"
      :class="{ 'cursor-not-allowed opacity-60': disabled }"
    >
      <input
        :type="multiple ? 'checkbox' : 'radio'"
        class="sr-only"
        :name="name"
        :value="option.key"
        :aria-label="option.label"
        :checked="chosen(option.key)"
        :disabled="disabled"
        @click.prevent="pick(option.key)"
      >
      {{ option.label }}
    </label>
  </div>
</template>
