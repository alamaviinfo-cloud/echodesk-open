<script setup lang="ts">
import type { SurveyQuestion } from "~/types/surveys";
import SurveyLocalizedInput from "~/components/surveys/SurveyLocalizedInput.vue";

/** Settings that only some types have: number range and whole numbers, how many choices, the rating scale. */
const props = defineProps<{ question: SurveyQuestion }>();
const { t } = useI18n();
const field = "h-10 w-24 rounded-lg border border-input bg-background px-2 text-sm tabular-nums";
const numberOrNull = (event: Event) => {
  const raw = (event.target as HTMLInputElement).value;
  return raw === "" ? null : Number(raw);
};
const SCALE_MAX = [2, 3, 4, 5, 6, 7, 8, 9, 10];
// Selections are whole counts from 0; a number answer may be any number.
const step = () => (props.question.type === "multiple_choice" ? 1 : "any");
</script>

<template>
  <div v-if="question.type === 'number' || question.type === 'multiple_choice'" class="flex flex-wrap items-end gap-3" data-testid="survey-type-settings">
    <label class="space-y-1 text-xs font-medium text-muted-foreground">
      <span class="block">{{ t(question.type === "number" ? "surveys.builder.min" : "surveys.builder.minSelections") }}</span>
      <input type="number" :step="step()" :min="question.type === 'multiple_choice' ? 0 : undefined" :class="field" :value="question.min ?? ''" @input="question.min = numberOrNull($event)">
    </label>
    <label class="space-y-1 text-xs font-medium text-muted-foreground">
      <span class="block">{{ t(question.type === "number" ? "surveys.builder.max" : "surveys.builder.maxSelections") }}</span>
      <input type="number" :step="step()" :min="question.type === 'multiple_choice' ? 1 : undefined" :class="field" :value="question.max ?? ''" @input="question.max = numberOrNull($event)">
    </label>
    <label v-if="question.type === 'number'" class="inline-flex min-h-10 items-center gap-2 text-sm">
      <input v-model="question.integer" type="checkbox" class="size-4 accent-primary-600"> {{ t("surveys.builder.integer") }}
    </label>
  </div>
  <div v-else-if="question.type === 'rating'" class="space-y-2" data-testid="survey-type-settings">
    <div class="flex flex-wrap items-end gap-3">
      <label class="space-y-1 text-xs font-medium text-muted-foreground">
        <span class="block">{{ t("surveys.builder.scaleFrom") }}</span>
        <select v-model.number="question.scale_min" class="h-10 rounded-lg border border-input bg-background px-2 text-sm"><option :value="0">0</option><option :value="1">1</option></select>
      </label>
      <label class="space-y-1 text-xs font-medium text-muted-foreground">
        <span class="block">{{ t("surveys.builder.scaleTo") }}</span>
        <select v-model.number="question.scale_max" class="h-10 rounded-lg border border-input bg-background px-2 text-sm"><option v-for="n in SCALE_MAX" :key="n" :value="n">{{ n }}</option></select>
      </label>
    </div>
    <div class="grid gap-2 sm:grid-cols-2">
      <SurveyLocalizedInput v-model="question.min_label" :label="t('surveys.builder.minLabel')" :maxlength="100" />
      <SurveyLocalizedInput v-model="question.max_label" :label="t('surveys.builder.maxLabel')" :maxlength="100" />
    </div>
  </div>
</template>
