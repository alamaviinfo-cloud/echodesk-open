<script setup lang="ts">
import { Languages } from "lucide-vue-next";
import type { ApplicationCatalogField } from "~/types/applications";
import type { FormMeta } from "~/composables/useApplicationFormEditor";
import { CHOICE_TYPES, hasFixedChoices, type DraftField } from "~/utils/applicationForms";
import { LANGS, optionsIncomplete, type FieldTextsByLang, type Lang } from "~/utils/applicationTranslations";
import ApplicationFieldTranslation from "~/components/applications/ApplicationFieldTranslation.vue";
import ApplicationFormTextsTranslation from "~/components/applications/ApplicationFormTextsTranslation.vue";

/**
 * The "Languages" tab of the form builder: one tab per language. The form's own language is written on the other tabs
 * (questions, texts); each other language gets the form's texts and every question's wording and option labels. A
 * missing translation falls back to English, then to the form's own text, on the public page.
 */
const props = defineProps<{
  meta: FormMeta;
  fields: DraftField[];
  fieldTexts: Record<string, FieldTextsByLang>;
  catalog: ApplicationCatalogField[];
  showErrors: boolean;
}>();
const lang = defineModel<Lang>("lang", { required: true });

const { t } = useI18n();
const tabs = computed(() => LANGS.map((key) => ({ key, label: t(`applications.languages.${key}`) })));
const own = computed(() => lang.value === props.meta.language);

function incomplete(field: DraftField): boolean {
  return props.showErrors && CHOICE_TYPES.has(field.field_type) && !hasFixedChoices(field, props.catalog)
    && optionsIncomplete(field.options, props.fieldTexts[field.uid]?.[lang.value]);
}
</script>

<template>
  <section class="space-y-v2-16" data-testid="builder-translations">
    <p class="text-v2-body-sm text-v2-muted">{{ t("applications.translations.intro") }}</p>
    <UiTabs v-model="lang" :tabs="tabs" variant="pills" id-prefix="builder-lang" />
    <div :id="`builder-lang-panel-${lang}`" role="tabpanel" class="space-y-v2-16">
      <p v-if="own" class="flex items-start gap-v2-8 rounded-v2-md bg-v2-subtle px-v2-12 py-v2-8 text-v2-body-sm" data-testid="translations-own">
        <Languages class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {{ t("applications.translations.ownLanguage", { language: t(`applications.languages.${lang}`) }) }}
      </p>
      <template v-else>
        <ApplicationFormTextsTranslation :meta="meta" :lang="lang" />
        <ol class="space-y-v2-12">
          <template v-for="(field, index) in fields" :key="field.uid">
            <ApplicationFieldTranslation
              v-if="fieldTexts[field.uid]"
              :field="field"
              :texts="fieldTexts[field.uid]![lang]"
              :lang="lang"
              :index="index"
              :fixed="hasFixedChoices(field, catalog)"
              :incomplete="incomplete(field)"
            />
          </template>
        </ol>
      </template>
    </div>
  </section>
</template>
