<script setup lang="ts">
import { computed, ref } from "vue";
import { ArrowDown, ArrowUp, GitBranch, Plus, Trash2 } from "lucide-vue-next";
import type { QuestionType, SurveyQuestion, SurveySection } from "~/types/surveys";
import SurveyBuilderQuestion from "~/components/surveys/SurveyBuilderQuestion.vue";
import SurveyConditionEditor from "~/components/surveys/SurveyConditionEditor.vue";
import SurveyLocalizedInput from "~/components/surveys/SurveyLocalizedInput.vue";
import { allKeys, earlierQuestions, moveItem, newQuestion, QUESTION_TYPES } from "~/utils/surveys/builder";
import { useBuilder } from "~/utils/surveys/builderContext";

/** A section (a page of the form): its title, its own condition and its questions. */
const props = defineProps<{ section: SurveySection; index: number; count: number; firstNumber: number }>();
const emit = defineEmits<{ move: [delta: number]; remove: [] }>();
const { t } = useI18n();
const dialog = useConfirm();
const builder = useBuilder();
const newType = ref<QuestionType>("single_choice");
const showCondition = ref(!!props.section.show_if);
const MAX_QUESTIONS = 100;
const sectionEarlier = computed(() => earlierQuestions(builder.definition, props.index, null));
const problem = computed(() => builder.problems.value[props.section.key]);

function addQuestion() {
  if (props.section.questions.length < MAX_QUESTIONS) props.section.questions.push(newQuestion(newType.value, allKeys(builder.definition)));
}
function replace(index: number, question: SurveyQuestion) {
  props.section.questions.splice(index, 1, question);
}
async function removeQuestion(index: number) {
  const ok = await dialog.confirm({ message: t("surveys.builder.removeQuestionConfirm"), danger: true, confirmText: t("common.delete") });
  if (ok) props.section.questions.splice(index, 1);
}
</script>

<template>
  <section class="space-y-3 rounded-card border border-border bg-surface-muted/60 p-3 sm:p-4" :data-builder-section="section.key">
    <div class="flex flex-wrap items-center gap-2">
      <h3 class="text-sm font-semibold">{{ t("surveys.builder.sectionN", { n: index + 1 }) }}</h3>
      <div class="ms-auto flex items-center gap-0.5">
        <UiIconButton size="sm" :label="t('surveys.builder.moveSectionUp')" :disabled="index === 0" @click="emit('move', -1)"><ArrowUp class="size-4" /></UiIconButton>
        <UiIconButton size="sm" :label="t('surveys.builder.moveSectionDown')" :disabled="index === count - 1" @click="emit('move', 1)"><ArrowDown class="size-4" /></UiIconButton>
        <UiIconButton size="sm" :label="t('surveys.builder.removeSection')" :disabled="count <= 1" @click="emit('remove')"><Trash2 class="size-4" /></UiIconButton>
      </div>
    </div>
    <div class="grid gap-2 sm:grid-cols-2">
      <SurveyLocalizedInput v-model="section.title" :label="t('surveys.builder.sectionTitle')" :maxlength="200" />
      <SurveyLocalizedInput v-model="section.description" :label="t('surveys.builder.sectionDescription')" :maxlength="1000" />
    </div>
    <UiButton v-if="!showCondition && index > 0" size="sm" variant="ghost" type="button" @click="showCondition = true">
      <GitBranch class="size-4" aria-hidden="true" /> {{ t("surveys.builder.condition.openSection") }}
    </UiButton>
    <SurveyConditionEditor v-if="showCondition" v-model="section.show_if" :earlier="sectionEarlier" />
    <p v-if="problem" class="text-sm text-danger" role="alert">{{ t(`surveys.builder.problems.${problem}`) }}</p>

    <SurveyBuilderQuestion
      v-for="(question, q) in section.questions"
      :key="question.key"
      :question="question"
      :number="firstNumber + q"
      :earlier="earlierQuestions(builder.definition, index, q)"
      :first="q === 0"
      :last="q === section.questions.length - 1"
      @replace="replace(q, $event)"
      @move="moveItem(section.questions, q, $event)"
      @remove="removeQuestion(q)"
    />

    <div class="flex flex-wrap items-center gap-2">
      <select v-model="newType" class="h-10 rounded-lg border border-input bg-background px-2 text-sm" :aria-label="t('surveys.builder.newType')" data-testid="survey-new-type">
        <option v-for="type in QUESTION_TYPES" :key="type" :value="type">{{ t(`surveys.types.${type}`) }}</option>
      </select>
      <UiButton size="sm" variant="outline" type="button" class="min-h-10" data-testid="survey-add-question" @click="addQuestion">
        <Plus class="size-4" aria-hidden="true" /> {{ t("surveys.builder.addQuestion") }}
      </UiButton>
    </div>
  </section>
</template>
