<script setup lang="ts" generic="Value extends string">
import { useId } from "vue";

// One choice as tappable chips over real radios (so `UiFormField` labels them as a group), sized for a thumb.
// Tapping the chosen chip again clears it unless `required` (an unanswered question stays unanswered). Each radio
// names itself with its chip's words (`aria-label`): a tree that skips the wrapping label must not read its code.
const props = defineProps<{ modelValue: Value | ""; options: { value: Value; label: string }[]; required?: boolean; testid?: string }>();
const emit = defineEmits<{ "update:modelValue": [value: Value | ""] }>();
const name = useId();

function pick(value: Value) {
  emit("update:modelValue", props.modelValue === value && !props.required ? "" : value);
}
</script>

<template>
  <div class="flex flex-wrap gap-v2-8" role="radiogroup" :data-testid="testid">
    <label
      v-for="option in options"
      :key="option.value"
      class="inline-flex min-h-11 cursor-pointer items-center rounded-full border border-v2-border bg-v2-surface px-v2-12 text-v2-body-sm text-v2-text transition-colors duration-150 has-[:checked]:border-v2-brand has-[:checked]:bg-v2-brand-soft has-[:checked]:font-medium has-[:checked]:text-v2-brand-text has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring"
    >
      <input type="radio" class="sr-only" :name="name" :value="option.value" :aria-label="option.label" :checked="modelValue === option.value" :data-value="option.value" @click.prevent="pick(option.value)">
      {{ option.label }}
    </label>
  </div>
</template>
