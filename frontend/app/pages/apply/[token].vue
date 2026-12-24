<script setup lang="ts">
import { nextTick, onMounted, watch } from "vue";
import { AlertCircle, ArrowLeft, ArrowRight, SearchX } from "lucide-vue-next";
import ApplyConsent from "~/components/apply/ApplyConsent.vue";
import ApplyField from "~/components/apply/ApplyField.vue";
import ApplyLanguageSwitch from "~/components/apply/ApplyLanguageSwitch.vue";
import ApplyProgress from "~/components/apply/ApplyProgress.vue";
import ApplyShell from "~/components/apply/ApplyShell.vue";
import ApplySuccess from "~/components/apply/ApplySuccess.vue";
import PublicStateCard from "~/components/public/PublicStateCard.vue";
import { useApplyForm } from "~/composables/useApplyForm";
import { useCamUi } from "~/composables/useCamUi";
import { dirOf, isLang } from "~/utils/applicationTranslations";

// Public application form (volunteer or aid) — no login, no app shell; also embeddable (?embed=1). Read in the
// screen's language (or `?lang=`) when the form has it; a form in several languages offers them, switching the
// screen's words too. Arabic reads right to left.
definePageMeta({ layout: false });

const { t, locale, setLocale } = useI18n();
const route = useRoute();
const embed = computed(() => route.query.embed === "1");
const urlLang = isLang(route.query.lang) ? route.query.lang : "";
const apply = useApplyForm(String(route.params.token), urlLang || (isLang(locale.value) ? locale.value : ""));
const { form, state, answers, errors, step, steps, currentFields, isLastStep, consent, consentError, website, submitting, submitError, result } = apply;
const languages = computed(() => form.value?.languages ?? []);
const formLang = computed(() => form.value?.language ?? "");

function chooseLanguage(lang: string) {
  void apply.switchLanguage(lang);
  if (isLang(lang) && locale.value !== lang && typeof setLocale === "function") void setLocale(lang);
}

// The screen's language changed (the switch, or the first visit's Turkish): read the form in it when it has it.
watch(locale, (next) => {
  if (languages.value.includes(next)) void apply.switchLanguage(next);
});
const formEl = ref<HTMLFormElement | null>(null);
// Classes only (typed answers survive the switch); Back · Next stay under the thumb.
const cam = useCamUi();

useHead({ title: computed(() => (form.value ? `${form.value.title} · ${form.value.charity_name}` : t("apply.pageTitle"))) });
onMounted(() => {
  if (urlLang && locale.value !== urlLang && typeof setLocale === "function") void setLocale(urlLang);
  void apply.load();
});

async function focusField(key: string | null) {
  if (!key) return;
  await nextTick();
  const wrapper = formEl.value?.querySelector<HTMLElement>(`[data-field="${key}"]`);
  const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  wrapper?.scrollIntoView?.({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
  wrapper?.querySelector<HTMLElement>("input, select, textarea")?.focus({ preventScroll: true });
}

async function goNext() {
  const invalid = apply.next();
  if (invalid) return focusField(invalid);
  await nextTick();
  formEl.value?.scrollIntoView?.({ block: "start" });
}

async function send() {
  const invalid = await apply.submit();
  await focusField(invalid);
  // The actions stay stuck at the bottom on a phone, so a refusal shown above them is brought into view.
  if (!invalid && cam.value && submitError.value) {
    await nextTick();
    formEl.value?.querySelector<HTMLElement>("[data-testid=apply-error]")?.scrollIntoView?.({ block: "center" });
  }
}
</script>

<template>
  <ApplyShell :embed="embed" :charity-name="form?.charity_name" :logo-url="form?.charity_logo_url" :color="form?.charity_color">
    <template v-if="languages.length > 1" #locale>
      <ApplyLanguageSwitch class="ms-auto shrink-0" :languages="languages" :current="formLang" :busy="apply.switching.value" @select="chooseLanguage" />
    </template>
    <div v-if="state === 'loading'" class="space-y-4" aria-busy="true">
      <span class="sr-only" role="status">{{ t("common.loading") }}</span>
      <UiSkeleton class="h-12 w-56" />
      <UiSkeleton class="h-96 w-full rounded-2xl" />
    </div>
    <PublicStateCard v-else-if="state === 'notFound'" :icon="SearchX" :title="t('apply.notFound')" :hint="t('apply.notFoundHint')" />
    <UiErrorState v-else-if="state === 'error'" :message="t('publicPage.loadFailed')" @retry="apply.load" />

    <ApplySuccess v-else-if="result" :result="result" :embed="embed" />

    <UiCard v-else-if="form" class="space-y-5 p-5 sm:p-6" :dir="formLang ? dirOf(formLang) : undefined" :lang="formLang || undefined" data-testid="apply-card">
      <header class="space-y-2">
        <h1 :class="cam ? 'cam-public-title' : 'text-2xl font-semibold leading-tight text-foreground text-balance'">{{ form.title }}</h1>
        <p v-if="form.intro && step === 0" class="whitespace-pre-line text-base leading-relaxed text-slate-600">{{ form.intro }}</p>
        <p class="text-sm text-slate-500">{{ t("apply.requiredNote") }}</p>
      </header>
      <ApplyProgress v-if="steps.length > 1" :step="step" :total="steps.length" />

      <form ref="formEl" class="space-y-5" novalidate data-testid="apply-form" @submit.prevent="isLastStep ? send() : goNext()">
        <ApplyField
          v-for="field in currentFields"
          :key="field.id"
          v-model="answers[field.id]"
          :field="field"
          :error="errors[field.id]"
          :max-file-mb="form.limits.max_file_mb"
          @update:model-value="apply.clearError(field.id)"
        />
        <!-- Honeypot: hidden from people (and screen readers); bots that fill every input give themselves away. -->
        <div class="absolute start-0 size-px overflow-hidden opacity-0 [clip-path:inset(50%)]" aria-hidden="true">
          <label>{{ t("apply.honeypot") }} <input v-model="website" type="text" name="website" tabindex="-1" autocomplete="off" /></label>
        </div>

        <ApplyConsent
          v-if="isLastStep"
          v-model="consent"
          :text="form.consent_text"
          :charity-name="form.charity_name"
          :privacy-url="form.charity_privacy_url"
          :error="consentError && !consent"
        />

        <div aria-live="polite" aria-atomic="true" data-testid="apply-error">
          <p v-if="submitError" class="flex items-start gap-2 rounded-lg bg-rose-50 px-3 py-2 text-base text-rose-800">
            <AlertCircle class="mt-1 size-4 shrink-0" aria-hidden="true" /> {{ t(submitError) }}
          </p>
        </div>

        <div :class="cam ? 'cam-public-actions flex gap-2' : 'flex gap-2'">
          <UiButton v-if="step > 0" type="button" variant="outline" size="lg" class="h-12" @click="apply.back">
            <ArrowLeft class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ t("apply.back") }}
          </UiButton>
          <UiButton type="submit" size="lg" class="h-12 flex-1" :loading="submitting" data-testid="apply-submit">
            <template v-if="isLastStep">{{ submitting ? t("publicPage.sending") : t("apply.submit") }}</template>
            <template v-else>{{ t("apply.next") }} <ArrowRight class="size-5 rtl:-scale-x-100" aria-hidden="true" /></template>
          </UiButton>
        </div>
      </form>
      <p class="text-center text-xs text-slate-500">{{ t("apply.footer", { charity: form.charity_name }) }}</p>
    </UiCard>
  </ApplyShell>
</template>
