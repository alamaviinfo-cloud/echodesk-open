<script setup lang="ts">
import { watch } from "vue";
import { Languages } from "lucide-vue-next";
import type { SurveyLang } from "~/types/surveys";
import { SURVEY_LANGS } from "~/utils/surveys/text";

/** The survey's languages, the default one (every text must be filled in it) and the one being edited now. */
const languages = defineModel<SurveyLang[]>("languages", { required: true });
const defaultLanguage = defineModel<SurveyLang>("defaultLanguage", { required: true });
const editLang = defineModel<SurveyLang>("editLang", { required: true });
const { t } = useI18n();

function toggle(code: SurveyLang) {
  const next = languages.value.includes(code) ? languages.value.filter((l) => l !== code) : [...languages.value, code];
  if (next.length) languages.value = SURVEY_LANGS.filter((l) => next.includes(l));
}
watch(languages, (list) => {
  if (!list.includes(defaultLanguage.value)) defaultLanguage.value = list[0]!;
  if (!list.includes(editLang.value)) editLang.value = defaultLanguage.value;
});
</script>

<template>
  <div class="flex flex-wrap items-end gap-x-6 gap-y-3 rounded-card border border-border bg-card p-3" data-testid="survey-builder-languages">
    <fieldset class="space-y-1">
      <legend class="flex items-center gap-1.5 text-xs font-medium text-muted-foreground"><Languages class="size-3.5" aria-hidden="true" /> {{ t("surveys.languages") }}</legend>
      <div class="flex flex-wrap gap-1.5">
        <label v-for="code in SURVEY_LANGS" :key="code" class="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-border px-2.5 text-sm">
          <input type="checkbox" class="size-4 accent-primary-600" :checked="languages.includes(code)" :data-language="code" @change="toggle(code)"> {{ t(`surveys.langNames.${code}`) }}
        </label>
      </div>
    </fieldset>
    <label v-if="languages.length > 1" class="space-y-1 text-xs font-medium text-muted-foreground">
      <span class="block">{{ t("surveys.defaultLanguage") }}</span>
      <select v-model="defaultLanguage" class="h-10 rounded-lg border border-input bg-background px-2 text-sm text-foreground">
        <option v-for="code in languages" :key="code" :value="code">{{ t(`surveys.langNames.${code}`) }}</option>
      </select>
    </label>
    <div v-if="languages.length > 1" role="group" :aria-label="t('surveys.builder.editLanguage')" class="inline-flex rounded-lg border border-border p-0.5">
      <button
        v-for="code in languages" :key="code" type="button" class="min-h-9 rounded-md px-3 text-sm font-medium"
        :class="editLang === code ? 'bg-primary text-primary-foreground' : 'hover:bg-muted'" :aria-pressed="editLang === code" :data-edit-lang="code" @click="editLang = code"
      >
        {{ t("surveys.builder.editIn", { language: t(`surveys.langNames.${code}`) }) }}
      </button>
    </div>
  </div>
</template>
