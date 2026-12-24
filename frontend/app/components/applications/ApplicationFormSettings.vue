<script setup lang="ts">
import { RotateCcw } from "lucide-vue-next";
import type { FormMeta } from "~/composables/useApplicationFormEditor";
import { LANGS, dirOf } from "~/utils/applicationTranslations";

// What the applicant reads: the form's language, title, welcome text, privacy text (required tick), thank-you message;
// on/off. The other languages are written on the "Languages" tab. The language is chosen when the form is made and then
// stays (`languageFixed`): the questions' options are in it and the answers hold them.
const props = defineProps<{ meta: FormMeta; titleError?: string; defaultConsent: string; defaultThankYou: string; languageFixed?: boolean }>();
const { t } = useI18n();
const dir = computed(() => dirOf(props.meta.language));
</script>

<template>
  <div class="space-y-4">
    <UiFormField v-if="!languageFixed" :label="t('applications.settings.language')" :hint="t('applications.settings.languageHint')">
      <select v-model="props.meta.language" class="ui-select" data-testid="settings-language">
        <option v-for="lang in LANGS" :key="lang" :value="lang" :lang="lang">{{ t(`applications.languages.${lang}`) }}</option>
      </select>
    </UiFormField>
    <div v-else class="space-y-v2-4" data-testid="settings-language-fixed">
      <p class="text-v2-body-sm font-v2-strong">{{ t("applications.settings.language") }}</p>
      <p class="text-v2-body" :lang="props.meta.language">{{ t(`applications.languages.${props.meta.language}`) }}</p>
      <p class="text-v2-caption text-v2-muted">{{ t("applications.settings.languageFixedHint") }}</p>
    </div>
    <UiFormField :label="t('applications.settings.title')" required :error="titleError">
      <UiInput v-model="props.meta.title" maxlength="200" :dir="dir" data-testid="settings-title" />
    </UiFormField>
    <UiFormField :label="t('applications.settings.intro')" :hint="t('applications.settings.introHint')">
      <UiTextarea v-model="props.meta.intro" :rows="4" :dir="dir" />
    </UiFormField>
    <UiFormField :label="t('applications.settings.consent')" :hint="t('applications.settings.consentHint')" required>
      <UiTextarea v-model="props.meta.consent_text" :rows="7" :dir="dir" data-testid="settings-consent" />
    </UiFormField>
    <UiButton v-if="props.meta.consent_text !== defaultConsent" size="sm" variant="ghost" @click="props.meta.consent_text = defaultConsent">
      <RotateCcw class="size-4" aria-hidden="true" /> {{ t("applications.settings.consentDefault") }}
    </UiButton>
    <UiFormField :label="t('applications.settings.thankYou')" :hint="t('applications.settings.thankYouHint')">
      <UiTextarea v-model="props.meta.thank_you_text" :rows="3" :dir="dir" />
    </UiFormField>
    <UiButton v-if="!props.meta.thank_you_text.trim()" size="sm" variant="ghost" @click="props.meta.thank_you_text = defaultThankYou">
      <RotateCcw class="size-4" aria-hidden="true" /> {{ t("applications.settings.thankYouDefault") }}
    </UiButton>
    <label class="flex min-h-11 items-start gap-3 rounded-xl border border-border p-3 text-sm">
      <input v-model="props.meta.is_active" type="checkbox" class="mt-0.5 size-5" data-testid="settings-active" />
      <span>
        <span class="block font-medium text-foreground">{{ t("applications.settings.active") }}</span>
        <span class="block text-slate-500">{{ t("applications.settings.activeHint") }}</span>
      </span>
    </label>
  </div>
</template>
