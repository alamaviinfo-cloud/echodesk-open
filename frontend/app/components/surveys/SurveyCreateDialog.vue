<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { SurveyLang, SurveyPurpose, SurveyTemplate } from "~/types/surveys";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { SURVEY_LANGS } from "~/utils/surveys/text";

/** New survey: a title, what it is for, its languages and a starting point (the server fills templates in tr/en/ar). */
const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: []; created: [id: string] }>();
const { t, locale } = useI18n();
const surveys = useSurveysApi();
const toast = useToast();

const PURPOSES: SurveyPurpose[] = ["needs_assessment", "satisfaction", "pdm", "internal", "other"];
const TEMPLATES: SurveyTemplate[] = ["blank", "needs_assessment", "satisfaction", "pdm", "staff"];
const TEMPLATE_PURPOSE: Record<SurveyTemplate, SurveyPurpose> = {
  blank: "other", needs_assessment: "needs_assessment", satisfaction: "satisfaction", pdm: "pdm", staff: "internal",
};

const title = ref("");
const template = ref<SurveyTemplate>("blank");
const purpose = ref<SurveyPurpose>("other");
const languages = ref<SurveyLang[]>(["en"]);
const defaultLanguage = ref<SurveyLang>("en");
const saving = ref(false);
const error = ref("");
const dirty = computed(() => !!title.value.trim());

watch(() => props.open, (open) => {
  if (!open) return;
  const mine = locale.value.slice(0, 2) as SurveyLang;
  defaultLanguage.value = SURVEY_LANGS.includes(mine) ? mine : "en";
  title.value = "";
  template.value = "blank";
  purpose.value = "other";
  languages.value = [defaultLanguage.value];
  error.value = "";
});
watch(template, (value) => (purpose.value = TEMPLATE_PURPOSE[value]));
watch(languages, (list) => {
  if (!list.includes(defaultLanguage.value)) defaultLanguage.value = list[0] ?? "en";
});

function toggleLanguage(code: SurveyLang) {
  const next = languages.value.includes(code) ? languages.value.filter((l) => l !== code) : [...languages.value, code];
  if (next.length) languages.value = SURVEY_LANGS.filter((l) => next.includes(l));
}

async function create() {
  error.value = title.value.trim() ? "" : t("surveys.create.titleRequired");
  if (error.value) return;
  saving.value = true;
  try {
    const survey = await surveys.create({
      title: { [defaultLanguage.value]: title.value.trim() }, purpose: purpose.value, languages: languages.value,
      default_language: defaultLanguage.value, template: template.value,
    });
    emit("created", survey.id);
  } catch (err) {
    toast.error(surveys.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('surveys.create.title')" :dirty="dirty" size="lg" @close="emit('close')">
    <form id="survey-create" class="space-y-4" @submit.prevent="create">
      <UiFormField :label="t('surveys.create.name')" :error="error" required>
        <UiInput v-model="title" :dir="defaultLanguage === 'ar' ? 'rtl' : undefined" data-testid="survey-create-title" />
      </UiFormField>
      <fieldset class="space-y-2">
        <legend class="text-sm font-medium">{{ t("surveys.create.template") }}</legend>
        <div class="grid gap-2 sm:grid-cols-2">
          <label v-for="key in TEMPLATES" :key="key" class="flex min-h-11 cursor-pointer items-start gap-2.5 rounded-lg border px-3 py-2 text-sm" :class="template === key ? 'border-primary bg-primary-50' : 'border-border'">
            <input v-model="template" type="radio" name="survey-template" :value="key" class="mt-0.5 size-4 accent-primary-600">
            <span><span class="block font-medium">{{ t(`surveys.templates.${key}`) }}</span><span class="text-muted-foreground">{{ t(`surveys.templateHints.${key}`) }}</span></span>
          </label>
        </div>
      </fieldset>
      <UiFormField :label="t('surveys.purpose')">
        <UiSelect v-model="purpose" :options="PURPOSES.map((p) => ({ value: p, label: t(`surveys.purposes.${p}`) }))" />
      </UiFormField>
      <fieldset class="space-y-2">
        <legend class="text-sm font-medium">{{ t("surveys.languages") }}</legend>
        <div class="flex flex-wrap gap-2">
          <label v-for="code in SURVEY_LANGS" :key="code" class="inline-flex min-h-11 items-center gap-2 rounded-lg border border-border px-3 text-sm">
            <input type="checkbox" class="size-4 accent-primary-600" :checked="languages.includes(code)" @change="toggleLanguage(code)"> {{ t(`surveys.langNames.${code}`) }}
          </label>
        </div>
      </fieldset>
      <UiFormField v-if="languages.length > 1" :label="t('surveys.defaultLanguage')" :hint="t('surveys.defaultLanguageHint')">
        <UiSelect v-model="defaultLanguage" :options="languages.map((code) => ({ value: code, label: t(`surveys.langNames.${code}`) }))" />
      </UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" form="survey-create" :loading="saving" data-testid="survey-create-submit">{{ t("surveys.create.submit") }}</UiButton>
    </template>
  </UiModal>
</template>
