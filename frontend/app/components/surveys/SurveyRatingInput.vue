<script setup lang="ts">
import { computed } from "vue";
import type { SurveyLang, SurveyQuestion } from "~/types/surveys";
import { localized } from "~/utils/surveys/text";

/** A rating scale (0/1 … up to 10) as a row of numbered buttons, with the end labels under it. */
const props = defineProps<{ question: SurveyQuestion; modelValue: unknown; lang: SurveyLang; fallbackLang: SurveyLang }>();
const emit = defineEmits<{ "update:modelValue": [value: number | null] }>();

const points = computed(() => {
  const out: number[] = [];
  for (let n = props.question.scale_min; n <= props.question.scale_max; n += 1) out.push(n);
  return out;
});
const minLabel = computed(() => localized(props.question.min_label, props.lang, props.fallbackLang));
const maxLabel = computed(() => localized(props.question.max_label, props.lang, props.fallbackLang));
</script>

<template>
  <div class="space-y-1.5">
    <div class="flex flex-wrap gap-1.5" dir="ltr">
      <button
        v-for="point in points"
        :key="point"
        type="button"
        class="grid size-11 place-items-center rounded-xl border text-base font-semibold tabular-nums transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        :class="modelValue === point ? 'border-primary bg-primary text-primary-foreground' : 'border-input bg-background hover:bg-muted'"
        :aria-pressed="modelValue === point"
        :data-rating="point"
        @click="emit('update:modelValue', modelValue === point ? null : point)"
      >
        {{ point }}
      </button>
    </div>
    <div v-if="minLabel || maxLabel" class="flex justify-between gap-3 text-sm text-muted-foreground">
      <span>{{ question.scale_min }} = {{ minLabel }}</span>
      <span v-if="maxLabel">{{ question.scale_max }} = {{ maxLabel }}</span>
    </div>
  </div>
</template>
