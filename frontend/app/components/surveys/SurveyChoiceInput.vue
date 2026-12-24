<script setup lang="ts">
import { computed } from "vue";
import type { SurveyLang, SurveyQuestion } from "~/types/surveys";
import { useSurveyChrome } from "~/composables/useSurveyChrome";
import { localized } from "~/utils/surveys/text";

/**
 * Single / multiple choice, likert and yes-no as big tappable tiles (44 px+), a dropdown as a native select.
 * Values are the options' `value`s (yes-no: true / false).
 */
const props = defineProps<{
  id: string;
  question: SurveyQuestion;
  modelValue: unknown;
  lang: SurveyLang;
  fallbackLang: SurveyLang;
  invalid?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: unknown] }>();
const st = useSurveyChrome();

const multiple = computed(() => props.question.type === "multiple_choice");
const choices = computed<{ value: string | boolean; label: string }[]>(() =>
  props.question.type === "yes_no"
    ? [{ value: true, label: st("surveys.renderer.yes") }, { value: false, label: st("surveys.renderer.no") }]
    : props.question.options.map((option) => ({ value: option.value, label: localized(option.label, props.lang, props.fallbackLang) })));
const selected = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const isOn = (value: string | boolean) => (multiple.value ? selected.value.includes(value) : props.modelValue === value);

function toggle(value: string | boolean) {
  if (!multiple.value) return emit("update:modelValue", props.modelValue === value && props.question.type !== "yes_no" ? null : value);
  const next = isOn(value) ? selected.value.filter((v) => v !== value) : [...selected.value, value];
  emit("update:modelValue", next);
}
const tileClass = (on: boolean) => on
  ? "border-primary bg-primary-50 text-foreground ring-1 ring-primary"
  : props.invalid ? "border-danger-border bg-background" : "border-input bg-background hover:bg-muted";
</script>

<template>
  <select
    v-if="question.type === 'dropdown'"
    :id="id"
    class="ui-select block h-12 w-full rounded-xl text-base"
    :value="typeof modelValue === 'string' ? modelValue : ''"
    :aria-invalid="invalid ? 'true' : undefined"
    @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value || null)"
  >
    <option value="">{{ st("surveys.renderer.choose") }}</option>
    <option v-for="choice in choices" :key="String(choice.value)" :value="choice.value">{{ choice.label }}</option>
  </select>
  <div v-else :class="question.type === 'yes_no' ? 'grid grid-cols-2 gap-2' : 'grid gap-2'">
    <p v-if="multiple && (question.min || question.max)" class="text-sm text-muted-foreground">
      {{ st("surveys.renderer.selectRange", { min: question.min ?? 0, max: question.max ?? choices.length }) }}
    </p>
    <label
      v-for="choice in choices"
      :key="String(choice.value)"
      class="flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border px-3.5 py-2.5 text-base transition-colors duration-150 focus-within:ring-2 focus-within:ring-ring"
      :class="tileClass(isOn(choice.value))"
      :data-choice="String(choice.value)"
    >
      <input
        :type="multiple ? 'checkbox' : 'radio'"
        :name="id"
        class="size-5 shrink-0 accent-primary-600"
        :checked="isOn(choice.value)"
        @change="toggle(choice.value)"
      >
      <span class="min-w-0 flex-1 leading-snug">{{ choice.label }}</span>
    </label>
  </div>
</template>
