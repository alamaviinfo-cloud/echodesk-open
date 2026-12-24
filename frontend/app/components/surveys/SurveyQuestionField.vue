<script setup lang="ts">
import { computed, useId } from "vue";
import { Lock } from "lucide-vue-next";
import type { SurveyLang, SurveyQuestion } from "~/types/surveys";
import SurveyChoiceInput from "~/components/surveys/SurveyChoiceInput.vue";
import SurveyGpsInput from "~/components/surveys/SurveyGpsInput.vue";
import SurveyPhotoInput from "~/components/surveys/SurveyPhotoInput.vue";
import SurveyRatingInput from "~/components/surveys/SurveyRatingInput.vue";
import SurveySignatureInput from "~/components/surveys/SurveySignatureInput.vue";
import { useSurveyChrome } from "~/composables/useSurveyChrome";
import { hasOptions } from "~/utils/surveys/builder";
import { localized } from "~/utils/surveys/text";

/** One question: its text, help, the input for its type and its error. */
const props = defineProps<{
  question: SurveyQuestion;
  modelValue: unknown;
  lang: SurveyLang;
  fallbackLang: SurveyLang;
  error?: string;
  allowMedia?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: unknown] }>();

const st = useSurveyChrome();
const id = useId();
const text = computed(() => localized(props.question.text, props.lang, props.fallbackLang));
const help = computed(() => localized(props.question.help, props.lang, props.fallbackLang));
const describedBy = computed(() => [help.value ? `${id}-help` : "", props.error ? `${id}-error` : ""].filter(Boolean).join(" ") || undefined);
const isGroup = computed(() => hasOptions(props.question.type) && props.question.type !== "dropdown" || ["yes_no", "rating"].includes(props.question.type));
const stringValue = computed(() => (typeof props.modelValue === "string" || typeof props.modelValue === "number" ? String(props.modelValue) : ""));
const inputClass = "block w-full rounded-xl border bg-background px-3.5 text-base text-foreground shadow-sm focus:outline-none focus:ring-2 focus:ring-ring";
const borderClass = computed(() => (props.error ? "border-danger-border" : "border-input"));

/** Typed digits stay as typed until they form a number (a decimal comma counts). */
function setNumber(raw: string) {
  const trimmed = raw.trim();
  if (!trimmed) return emit("update:modelValue", null);
  const parsed = Number(trimmed.replace(",", "."));
  emit("update:modelValue", Number.isFinite(parsed) ? parsed : trimmed);
}
</script>

<template>
  <div
    class="space-y-2"
    :data-question="question.key"
    :role="isGroup ? 'group' : undefined"
    :aria-labelledby="isGroup ? `${id}-label` : undefined"
    :aria-describedby="isGroup ? describedBy : undefined"
  >
    <label :id="`${id}-label`" :for="isGroup ? undefined : id" class="block text-base font-medium leading-snug text-foreground">
      {{ text }}
      <span v-if="question.required" class="text-danger" :title="st('surveys.renderer.required')">*</span>
      <span v-if="question.required" class="sr-only">({{ st("surveys.renderer.required") }})</span>
      <Lock v-if="question.sensitive" class="ms-1 inline size-3.5 text-muted-foreground" :aria-label="st('surveys.renderer.sensitive')" />
    </label>
    <p v-if="help" :id="`${id}-help`" class="whitespace-pre-line text-sm text-muted-foreground">{{ help }}</p>

    <input
      v-if="question.type === 'short_text'"
      :id="id" type="text" maxlength="500" :value="stringValue" :class="[inputClass, borderClass, 'h-12']"
      :aria-describedby="describedBy" :aria-invalid="error ? 'true' : undefined"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    >
    <textarea
      v-else-if="question.type === 'long_text'"
      :id="id" rows="4" maxlength="5000" :value="stringValue" :class="[inputClass, borderClass, 'py-2.5']"
      :aria-describedby="describedBy" :aria-invalid="error ? 'true' : undefined"
      @input="emit('update:modelValue', ($event.target as HTMLTextAreaElement).value)"
    />
    <input
      v-else-if="question.type === 'number'"
      :id="id" type="text" :inputmode="question.integer ? 'numeric' : 'decimal'" dir="ltr" :value="stringValue"
      :class="[inputClass, borderClass, 'h-12 tabular-nums']" :aria-describedby="describedBy" :aria-invalid="error ? 'true' : undefined"
      @input="setNumber(($event.target as HTMLInputElement).value)"
    >
    <input
      v-else-if="question.type === 'date'"
      :id="id" type="date" min="1900-01-01" max="2100-12-31" :value="stringValue" :class="[inputClass, borderClass, 'h-12']"
      :aria-describedby="describedBy" :aria-invalid="error ? 'true' : undefined"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value || null)"
    >
    <SurveyChoiceInput
      v-else-if="hasOptions(question.type) || question.type === 'yes_no'"
      :id="id" :question="question" :model-value="modelValue" :lang="lang" :fallback-lang="fallbackLang" :invalid="!!error"
      @update:model-value="emit('update:modelValue', $event)"
    />
    <SurveyRatingInput
      v-else-if="question.type === 'rating'"
      :question="question" :model-value="modelValue" :lang="lang" :fallback-lang="fallbackLang"
      @update:model-value="emit('update:modelValue', $event)"
    />
    <SurveyGpsInput v-else-if="question.type === 'gps'" :model-value="modelValue" @update:model-value="emit('update:modelValue', $event)" />
    <template v-else-if="allowMedia">
      <SurveyPhotoInput v-if="question.type === 'photo'" :model-value="modelValue" @update:model-value="emit('update:modelValue', $event)" />
      <SurveySignatureInput v-else :model-value="modelValue" :title="text" @update:model-value="emit('update:modelValue', $event)" />
    </template>
    <p v-else class="text-sm text-muted-foreground">{{ st("surveys.renderer.mediaUnavailable") }}</p>

    <p v-if="error" :id="`${id}-error`" class="text-sm text-danger" role="alert" data-testid="survey-question-error">{{ error }}</p>
  </div>
</template>
