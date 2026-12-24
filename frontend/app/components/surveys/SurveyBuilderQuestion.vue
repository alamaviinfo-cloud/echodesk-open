<script setup lang="ts">
import { computed, ref } from "vue";
import { ArrowDown, ArrowUp, GitBranch, Trash2 } from "lucide-vue-next";
import type { QuestionType, SurveyQuestion } from "~/types/surveys";
import SurveyBuilderOptions from "~/components/surveys/SurveyBuilderOptions.vue";
import SurveyBuilderTypeSettings from "~/components/surveys/SurveyBuilderTypeSettings.vue";
import SurveyConditionEditor from "~/components/surveys/SurveyConditionEditor.vue";
import SurveyLocalizedInput from "~/components/surveys/SurveyLocalizedInput.vue";
import { hasOptions, QUESTION_TYPES, withType } from "~/utils/surveys/builder";
import { useBuilder } from "~/utils/surveys/builderContext";

/** One question in the builder: wording per language, type, flags, type settings and its condition. */
const props = defineProps<{ question: SurveyQuestion; number: number; earlier: SurveyQuestion[]; first: boolean; last: boolean }>();
const emit = defineEmits<{ replace: [question: SurveyQuestion]; move: [delta: number]; remove: [] }>();
const { t } = useI18n();
const builder = useBuilder();
const showCondition = ref(!!props.question.show_if);
const problem = computed(() => builder.problems.value[props.question.key]);
const serverError = computed(() => (builder.serverError.value?.key === props.question.key ? builder.serverError.value.message : ""));
</script>

<template>
  <article
    class="space-y-3 rounded-xl border bg-card p-3 sm:p-4"
    :class="problem || serverError ? 'border-danger-border' : 'border-border'"
    :data-builder-question="question.key"
  >
    <div class="flex flex-wrap items-center gap-2">
      <span class="grid size-7 shrink-0 place-items-center rounded-full bg-surface-muted text-xs font-semibold tabular-nums">{{ number }}</span>
      <select
        class="h-10 min-w-0 flex-1 basis-40 rounded-lg border border-input bg-background px-2 text-sm"
        :value="question.type"
        :aria-label="t('surveys.builder.type')"
        data-testid="survey-question-type"
        @change="emit('replace', withType(question, ($event.target as HTMLSelectElement).value as QuestionType))"
      >
        <option v-for="type in QUESTION_TYPES" :key="type" :value="type">{{ t(`surveys.types.${type}`) }}</option>
      </select>
      <div class="ms-auto flex items-center gap-0.5">
        <UiIconButton size="sm" :label="t('surveys.builder.moveUp')" :disabled="first" @click="emit('move', -1)"><ArrowUp class="size-4" /></UiIconButton>
        <UiIconButton size="sm" :label="t('surveys.builder.moveDown')" :disabled="last" @click="emit('move', 1)"><ArrowDown class="size-4" /></UiIconButton>
        <UiIconButton size="sm" :label="t('surveys.builder.removeQuestion')" data-testid="survey-question-remove" @click="emit('remove')"><Trash2 class="size-4" /></UiIconButton>
      </div>
    </div>

    <SurveyLocalizedInput v-model="question.text" :label="t('surveys.builder.questionText')" :maxlength="1000" multiline required />
    <SurveyLocalizedInput v-model="question.help" :label="t('surveys.builder.help')" :maxlength="500" />

    <SurveyBuilderOptions v-if="hasOptions(question.type)" :options="question.options" />
    <SurveyBuilderTypeSettings :question="question" />

    <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
      <label class="inline-flex min-h-10 items-center gap-2 text-sm"><input v-model="question.required" type="checkbox" class="size-4 accent-primary-600"> {{ t("surveys.builder.required") }}</label>
      <label class="inline-flex min-h-10 items-center gap-2 text-sm" :title="t('surveys.builder.sensitiveHint')"><input v-model="question.sensitive" type="checkbox" class="size-4 accent-primary-600" data-testid="survey-question-sensitive"> {{ t("surveys.builder.sensitive") }}</label>
      <UiButton v-if="!showCondition" size="sm" variant="ghost" type="button" data-testid="survey-question-condition" @click="showCondition = true">
        <GitBranch class="size-4" aria-hidden="true" /> {{ t("surveys.builder.condition.open") }}
      </UiButton>
    </div>
    <SurveyConditionEditor v-if="showCondition" v-model="question.show_if" :earlier="earlier" />

    <p v-if="serverError || problem" class="text-sm text-danger" role="alert" data-testid="survey-question-problem">
      {{ serverError || t(`surveys.builder.problems.${problem}`) }}
    </p>
  </article>
</template>
