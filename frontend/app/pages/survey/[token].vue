<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { AlertCircle, SearchX } from "lucide-vue-next";
import PublicBrandHeader from "~/components/public/PublicBrandHeader.vue";
import PublicStateCard from "~/components/public/PublicStateCard.vue";
import SurveyConsent from "~/components/surveys/SurveyConsent.vue";
import SurveyLanguageSwitch from "~/components/surveys/SurveyLanguageSwitch.vue";
import SurveyRenderer from "~/components/surveys/SurveyRenderer.vue";
import SurveyThanks from "~/components/surveys/SurveyThanks.vue";
import { provideSurveyChrome } from "~/composables/useSurveyChrome";
import { useCamPublicField } from "~/composables/useCamPublicField";
import { usePublicSurvey } from "~/composables/usePublicSurvey";
import { dirOfLang, localized } from "~/utils/surveys/text";

// Public survey link — no login, no app shell. The whole page speaks the survey language the visitor picks.
definePageMeta({ layout: false });

const { t } = useI18n();
const route = useRoute();
const page = usePublicSurvey(String(route.params.token));
const { survey, state, lang, answers, consent, consentError, website, submitting, submitError, questionErrors, thankYou } = page;
const st = provideSurveyChrome(() => lang.value);
const renderer = ref<InstanceType<typeof SurveyRenderer> | null>(null);

const fallback = computed(() => survey.value?.default_language ?? "en");
const text = (value: Parameters<typeof localized>[0]) => localized(value, lang.value, fallback.value);
const serverErrors = computed(() => Object.fromEntries(Object.entries(questionErrors.value).map(([key, code]) => [key, st(`surveys.renderer.errors.${code}`)])));

// The light field (the survey payload has no organization colour), the sections a
// sheet, the thanks a full drop; classes only, so answers survive the switch.
const field = ref<HTMLElement | null>(null);
const cam = useCamPublicField(field, () => "");

useHead({ title: computed(() => (survey.value ? `${text(survey.value.title)} · ${survey.value.charity_name}` : t("surveys.public.pageTitle"))) });
onMounted(page.load);

async function send(visible: Record<string, unknown>) {
  const key = await page.submit(visible);
  if (key) await renderer.value?.focusQuestion(key);
}
</script>

<template>
  <div ref="field" :class="cam ? 'cam-field cam-public' : 'min-h-screen bg-app-bg px-4 pb-12 pt-4 pt-safe sm:pt-8'" :dir="dirOfLang(lang)" :lang="lang" data-testid="survey-public">
    <main class="mx-auto max-w-xl space-y-4">
      <div class="flex items-start justify-between gap-3">
        <PublicBrandHeader v-if="survey" :name="survey.charity_name" :logo-url="survey.charity_logo_url" class="!mb-0 min-w-0" />
        <SurveyLanguageSwitch v-if="survey" v-model="lang" :languages="survey.languages" :label="st('surveys.public.language')" class="ms-auto shrink-0" />
      </div>

      <div v-if="state === 'loading'" class="space-y-4" aria-busy="true">
        <span class="sr-only" role="status">{{ t("common.loading") }}</span>
        <UiSkeleton class="h-12 w-56" />
        <UiSkeleton class="h-96 w-full rounded-2xl" />
      </div>
      <PublicStateCard v-else-if="state === 'notFound'" :icon="SearchX" :title="st('surveys.public.notFound')" :hint="st('surveys.public.notFoundHint')" />
      <UiErrorState v-else-if="state === 'error'" :message="st('surveys.public.loadFailed')" @retry="page.load" />

      <UiCard v-else-if="survey && thankYou" class="p-5 sm:p-6">
        <SurveyThanks :text="text(thankYou)" />
      </UiCard>

      <UiCard v-else-if="survey" class="space-y-5 p-5 sm:p-6">
        <header class="space-y-2">
          <h1 :class="cam ? 'cam-public-title' : 'text-2xl font-semibold leading-tight text-foreground text-balance'">{{ text(survey.title) }}</h1>
          <p v-if="text(survey.description)" class="whitespace-pre-line text-base leading-relaxed text-muted-foreground">{{ text(survey.description) }}</p>
          <p v-if="survey.anonymous" class="text-sm text-muted-foreground" data-testid="survey-anonymous">{{ st("surveys.public.anonymous") }}</p>
        </header>
        <SurveyRenderer
          ref="renderer"
          v-model="answers"
          :definition="survey.version.definition"
          :lang="lang"
          :fallback-lang="fallback"
          :submitting="submitting"
          :server-errors="serverErrors"
          @submit="send"
        >
          <template #before-submit>
            <!-- Honeypot: hidden from people (and screen readers); bots that fill every input give themselves away. -->
            <div class="absolute start-0 size-px overflow-hidden opacity-0 [clip-path:inset(50%)]" aria-hidden="true">
              <label>website <input v-model="website" type="text" name="website" tabindex="-1" autocomplete="off"></label>
            </div>
            <SurveyConsent v-model="consent" :text="text(survey.consent_text)" :charity-name="survey.charity_name" :privacy-url="survey.charity_privacy_url" :error="consentError && !consent" />
            <p v-if="submitError" class="flex items-start gap-2 rounded-lg bg-danger-surface px-3 py-2 text-base text-danger" role="alert" data-testid="survey-submit-error">
              <AlertCircle class="mt-1 size-4 shrink-0" aria-hidden="true" /> {{ st(`surveys.public.errors.${submitError}`) }}
            </p>
          </template>
        </SurveyRenderer>
      </UiCard>
    </main>
  </div>
</template>
