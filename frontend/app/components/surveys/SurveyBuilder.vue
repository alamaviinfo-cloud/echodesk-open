<script setup lang="ts">
import { useCamStickyBar } from "~/composables/useCamStickyBar";
import { computed, nextTick, provide, reactive, ref, watch } from "vue";
import { Eye, History, Plus, Save } from "lucide-vue-next";
import type { SurveyLang, SurveyOut } from "~/types/surveys";
import SurveyBuilderLanguages from "~/components/surveys/SurveyBuilderLanguages.vue";
import SurveyBuilderSection from "~/components/surveys/SurveyBuilderSection.vue";
import SurveyRenderer from "~/components/surveys/SurveyRenderer.vue";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { allKeys, definitionProblems, moveItem, newSection, normalizeDefinition } from "~/utils/surveys/builder";
import { BUILDER_KEY } from "~/utils/surveys/builderContext";
import type { Answers } from "~/utils/surveys/conditions";

/**
 * "Questions": sections and questions of the current version, edited as a draft and saved whole
 * (`PUT /definition`). Once the version has responses a save makes a new version; old responses keep theirs.
 */
const props = defineProps<{ survey: SurveyOut; canManage: boolean }>();
const emit = defineEmits<{ saved: [survey: SurveyOut] }>();
const { t } = useI18n();
// An opaque bar that stops above the phone tab bar.
const stickyBar = useCamStickyBar();
const api = useSurveysApi();
const toast = useToast();

const draft = reactive(normalizeDefinition(props.survey.version.definition));
const languages = ref<SurveyLang[]>([...props.survey.languages]);
const defaultLanguage = ref<SurveyLang>(props.survey.default_language);
const editLang = ref<SurveyLang>(props.survey.default_language);
const snapshot = ref("");
const tried = ref(false);
const saving = ref(false);
const serverError = ref<{ key: string; message: string } | null>(null);
const previewing = ref(false);
const previewAnswers = ref<Answers>({});

const state = () => JSON.stringify({ draft, languages: languages.value, defaultLanguage: defaultLanguage.value });
const dirty = computed(() => props.canManage && state() !== snapshot.value);
const problems = computed(() => (tried.value ? definitionProblems(draft, defaultLanguage.value, props.survey.public_enabled) : {}));
const answered = computed(() => props.survey.version.response_count > 0);
const firstNumbers = computed(() => draft.sections.map((_, s) => 1 + draft.sections.slice(0, s).reduce((n, sec) => n + sec.questions.length, 0)));
useUnsavedGuard(dirty);

function reset(survey: SurveyOut) {
  Object.assign(draft, normalizeDefinition(survey.version.definition));
  languages.value = [...survey.languages];
  defaultLanguage.value = survey.default_language;
  if (!languages.value.includes(editLang.value)) editLang.value = survey.default_language;
  tried.value = false;
  serverError.value = null;
  snapshot.value = state();
}
reset(props.survey);
watch(() => props.survey.updated_at, () => !dirty.value && reset(props.survey));

provide(BUILDER_KEY, { definition: draft, editLang, defaultLang: defaultLanguage, problems, serverError, readonly: computed(() => !props.canManage) });

function addSection() {
  if (draft.sections.length < 50) draft.sections.push(newSection(allKeys(draft)));
}

async function showProblem(key: string) {
  await nextTick();
  document.querySelector<HTMLElement>(`[data-builder-question="${key}"], [data-builder-section="${key}"]`)?.scrollIntoView?.({ block: "center" });
}

async function save() {
  tried.value = true;
  serverError.value = null;
  const first = Object.keys(problems.value)[0];
  if (first) return showProblem(first);
  saving.value = true;
  try {
    const before = props.survey.version.number;
    const saved = await api.saveDefinition(props.survey.id, { definition: JSON.parse(JSON.stringify(draft)), languages: [...languages.value], default_language: defaultLanguage.value });
    toast.success(saved.version.number > before ? t("surveys.builder.savedNewVersion", { n: saved.version.number }) : t("surveys.builder.saved"));
    emit("saved", saved);
    reset(saved);
  } catch (err) {
    const key = (err as { question_key?: unknown }).question_key;
    const message = api.resolveError(err);
    toast.error(message);
    if (typeof key === "string") {
      serverError.value = { key, message };
      void showProblem(key);
    }
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="space-y-4" data-testid="survey-builder">
    <p v-if="answered && canManage" class="flex items-start gap-2 rounded-lg border border-info-border bg-info-surface px-3 py-2 text-sm text-info" data-testid="survey-version-note">
      <History class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("surveys.builder.versionNote", { n: survey.version.number + 1 }) }}
    </p>
    <fieldset :disabled="!canManage" class="min-w-0 space-y-4">
      <SurveyBuilderLanguages v-model:languages="languages" v-model:default-language="defaultLanguage" v-model:edit-lang="editLang" />
      <SurveyBuilderSection
        v-for="(section, index) in draft.sections"
        :key="section.key"
        :section="section"
        :index="index"
        :count="draft.sections.length"
        :first-number="firstNumbers[index] ?? 1"
        @move="moveItem(draft.sections, index, $event)"
        @remove="draft.sections.splice(index, 1)"
      />
      <UiButton v-if="canManage" variant="outline" type="button" data-testid="survey-add-section" @click="addSection">
        <Plus class="size-4" aria-hidden="true" /> {{ t("surveys.builder.addSection") }}
      </UiButton>
    </fieldset>

    <div :class="stickyBar" class="sticky -bottom-4 z-10 flex flex-wrap items-center justify-end gap-2 border-t border-border bg-background/95 py-3 backdrop-blur md:-bottom-6 lg:-bottom-8">
      <span v-if="dirty" class="me-auto text-sm text-muted-foreground">{{ t("surveys.builder.unsaved") }}</span>
      <UiButton variant="outline" type="button" @click="previewAnswers = {}; previewing = true"><Eye class="size-4" aria-hidden="true" /> {{ t("surveys.builder.preview") }}</UiButton>
      <UiButton v-if="canManage" type="button" :loading="saving" :disabled="!dirty" data-testid="survey-builder-save" @click="save">
        <Save class="size-4" aria-hidden="true" /> {{ t("surveys.builder.save") }}
      </UiButton>
    </div>

    <UiModal :open="previewing" :title="t('surveys.builder.preview')" :guard="false" size="md" @close="previewing = false">
      <SurveyRenderer v-model="previewAnswers" :definition="draft" :lang="editLang" :fallback-lang="defaultLanguage" allow-media @submit="previewing = false; toast.success(t('surveys.builder.previewDone'))" />
    </UiModal>
  </div>
</template>
