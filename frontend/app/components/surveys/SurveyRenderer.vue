<script setup lang="ts">
import { useCamStickyBar } from "~/composables/useCamStickyBar";
import { computed, nextTick, ref, watch } from "vue";
import { ArrowLeft, ArrowRight } from "lucide-vue-next";
import type { SurveyDefinition, SurveyLang } from "~/types/surveys";
import SurveyQuestionField from "~/components/surveys/SurveyQuestionField.vue";
import SurveyProgress from "~/components/surveys/SurveyProgress.vue";
import { provideSurveyChrome } from "~/composables/useSurveyChrome";
import { validateAnswers, type AnswerProblem } from "~/utils/surveys/answers";
import { computeVisibility, visibleAnswers, type Answers } from "~/utils/surveys/conditions";
import { dirOfLang, localized } from "~/utils/surveys/text";

/**
 * One survey form, shared by the public link, the internal answer page and field collection: one section per page
 * (visible ones only), skip logic live, required only when shown, the texts in `lang` (default language when
 * empty) and the whole form right to left in Arabic whatever the app's language is.
 */
const props = defineProps<{
  definition: SurveyDefinition;
  lang: SurveyLang;
  fallbackLang: SurveyLang;
  submitting?: boolean;
  /** Server refusals by question key (already worded). */
  serverErrors?: Record<string, string>;
  /** Photo and signature questions can be answered (never on the public link). */
  allowMedia?: boolean;
}>();
const answers = defineModel<Answers>({ required: true });
const emit = defineEmits<{ submit: [answers: Answers] }>();
// An opaque bar that stops above the phone tab bar.
const stickyBar = useCamStickyBar();

const st = provideSurveyChrome(() => props.lang);
const root = ref<HTMLElement | null>(null);
const step = ref(0);
const problems = ref<Record<string, AnswerProblem>>({});

const visibility = computed(() => computeVisibility(props.definition, answers.value));
const sections = computed(() => props.definition.sections.filter((s) => visibility.value.sections.has(s.key)));
const section = computed(() => sections.value[Math.min(step.value, sections.value.length - 1)] ?? null);
const questions = computed(() => section.value?.questions.filter((q) => visibility.value.questions.has(q.key)) ?? []);
const isLast = computed(() => step.value >= sections.value.length - 1);
const text = (value: Parameters<typeof localized>[0]) => localized(value, props.lang, props.fallbackLang);

watch(() => sections.value.length, (count) => {
  if (step.value > count - 1) step.value = Math.max(0, count - 1);
});

function errorOf(key: string): string {
  const problem = problems.value[key];
  return problem ? st(`surveys.renderer.errors.${problem}`) : props.serverErrors?.[key] ?? "";
}

function setAnswer(key: string, value: unknown) {
  answers.value = { ...answers.value, [key]: value };
  if (problems.value[key]) problems.value = Object.fromEntries(Object.entries(problems.value).filter(([k]) => k !== key));
}

/** Shows the section holding that question and focuses it (a client check or a server refusal). */
async function focusQuestion(key: string) {
  const index = sections.value.findIndex((s) => s.questions.some((q) => q.key === key));
  if (index >= 0) step.value = index;
  await nextTick();
  const box = root.value?.querySelector<HTMLElement>(`[data-question="${key}"]`);
  box?.scrollIntoView?.({ block: "center" });
  box?.querySelector<HTMLElement>("input, select, textarea, button")?.focus({ preventScroll: true });
}

function check(keys?: Set<string>): string | null {
  problems.value = validateAnswers(props.definition, answers.value, keys);
  return Object.keys(problems.value)[0] ?? null;
}

async function next() {
  const bad = check(new Set(questions.value.map((q) => q.key)));
  if (bad) return focusQuestion(bad);
  step.value += 1;
  await nextTick();
  root.value?.scrollIntoView?.({ block: "start" });
}

async function back() {
  if (step.value > 0) step.value -= 1;
}

function submit() {
  const bad = check();
  if (bad) return void focusQuestion(bad);
  emit("submit", visibleAnswers(props.definition, answers.value));
}

defineExpose({ focusQuestion });
</script>

<template>
  <div ref="root" :dir="dirOfLang(lang)" :lang="lang" class="space-y-5 text-start" data-testid="survey-renderer">
    <SurveyProgress v-if="sections.length > 1" :current="step + 1" :total="sections.length" />
    <form class="space-y-5" novalidate data-testid="survey-form" @submit.prevent="isLast ? submit() : next()">
      <header v-if="section && (text(section.title) || text(section.description))" class="space-y-1">
        <h2 v-if="text(section.title)" class="text-lg font-semibold text-foreground">{{ text(section.title) }}</h2>
        <p v-if="text(section.description)" class="whitespace-pre-line text-sm text-muted-foreground">{{ text(section.description) }}</p>
      </header>
      <SurveyQuestionField
        v-for="question in questions"
        :key="question.key"
        :question="question"
        :model-value="answers[question.key]"
        :lang="lang"
        :fallback-lang="fallbackLang"
        :error="errorOf(question.key)"
        :allow-media="allowMedia"
        @update:model-value="setAnswer(question.key, $event)"
      />
      <p v-if="!questions.length" class="text-sm text-muted-foreground" data-testid="survey-empty-section">{{ st("surveys.renderer.emptySection") }}</p>
      <slot v-if="isLast" name="before-submit" />
      <div :class="stickyBar" class="sticky bottom-0 z-10 -mx-1 flex gap-2 bg-background/95 px-1 pb-safe-3 pt-2 backdrop-blur">
        <UiButton v-if="step > 0" type="button" variant="outline" size="lg" class="h-12" data-testid="survey-back" @click="back">
          <ArrowLeft class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ st("surveys.renderer.back") }}
        </UiButton>
        <UiButton type="submit" size="lg" class="h-12 flex-1" :loading="submitting" data-testid="survey-next">
          <template v-if="isLast">{{ st("surveys.renderer.submit") }}</template>
          <template v-else>{{ st("surveys.renderer.next") }} <ArrowRight class="size-5 rtl:-scale-x-100" aria-hidden="true" /></template>
        </UiButton>
      </div>
    </form>
  </div>
</template>
