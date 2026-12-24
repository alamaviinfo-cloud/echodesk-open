<script setup lang="ts">
import type { FormMeta } from "~/composables/useApplicationFormEditor";
import { dirOf, type FormTexts, type Lang } from "~/utils/applicationTranslations";

// The form's own texts (title, welcome, privacy text, thank-you) in one other language; the form's text shows above each.
const props = defineProps<{ meta: FormMeta; lang: Lang }>();

const { t } = useI18n();
const TEXTS: { key: keyof FormTexts; label: string; rows: number; max: number }[] = [
  { key: "title", label: "applications.settings.title", rows: 0, max: 200 },
  { key: "intro", label: "applications.settings.intro", rows: 3, max: 5000 },
  { key: "consent_text", label: "applications.settings.consent", rows: 5, max: 10000 },
  { key: "thank_you_text", label: "applications.settings.thankYou", rows: 2, max: 2000 },
];
const texts = computed(() => props.meta.translations[props.lang]);
const dir = computed(() => dirOf(props.lang));
const ownDir = computed(() => dirOf(props.meta.language));
</script>

<template>
  <UiSection :title="t('applications.translations.formTexts')" data-testid="translation-form-texts">
    <div class="space-y-v2-12">
      <UiFormField v-for="item in TEXTS" :key="item.key" :label="t(item.label)">
        <p v-if="meta[item.key]" class="mb-v2-4 line-clamp-2 whitespace-pre-line text-v2-caption text-v2-muted" :dir="ownDir" :lang="meta.language">
          {{ meta[item.key] }}
        </p>
        <UiInput v-if="!item.rows" v-model="texts[item.key]" :maxlength="item.max" :dir="dir" :lang="lang" :data-testid="`translation-${item.key}`" />
        <UiTextarea v-else v-model="texts[item.key]" :rows="item.rows" :maxlength="item.max" :dir="dir" :lang="lang" :data-testid="`translation-${item.key}`" />
      </UiFormField>
    </div>
  </UiSection>
</template>
