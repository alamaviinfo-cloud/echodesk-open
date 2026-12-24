<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ClipboardPen, SearchX } from "lucide-vue-next";
import type { CollectSurvey, SurveyLang } from "~/types/surveys";
import SurveyFieldLink, { type FieldLink } from "~/components/surveys/SurveyFieldLink.vue";
import SurveyLanguageSwitch from "~/components/surveys/SurveyLanguageSwitch.vue";
import SurveyRenderer from "~/components/surveys/SurveyRenderer.vue";
import SurveyThanks from "~/components/surveys/SurveyThanks.vue";
import { useOnlineStatus } from "~/composables/useOnlineStatus";
import { useSurveyCollect } from "~/composables/useSurveyCollect";
import { useSentForm } from "~/composables/useSentForm";
import { answersOf, queuedFrom } from "~/utils/surveys/collector";
import type { Answers } from "~/utils/surveys/conditions";
import { anyText, dirOfLang, localized, uiSurveyLang } from "~/utils/surveys/text";

// Fill one survey (internal answer or field collection). Everything goes through the device queue, so a form
// filled offline is kept and sent when the network is back; the form opens offline from the cached definition.
definePageMeta({ middleware: "auth" });

const { t, locale } = useI18n();
const route = useRoute();
const api = useApi();
const { ready } = useSurveyCollect();
const online = useOnlineStatus();
const surveyId = String(route.params.id);
const survey = ref<CollectSurvey | null>(null);
const state = ref<"loading" | "ready" | "missing" | "error">("loading");
const loadError = ref("");
const lang = ref<SurveyLang>("en");
const channel = ref<"internal" | "field">("field");
const answers = ref<Answers>({});
const link = ref<FieldLink>({ beneficiary: null, location_label: "" });
const submitting = ref(false);
const serverErrors = ref<Record<string, string>>({});
const formError = ref("");
const done = ref(false);
const { waiting, follow } = useSentForm(() => done.value && void navigateTo("/surveys/collect"));
const startedAt = ref(new Date().toISOString());
const renderer = ref<InstanceType<typeof SurveyRenderer> | null>(null);
let replaces: string | null = null;

const title = computed(() => (survey.value ? anyText(survey.value.title, uiSurveyLang(locale.value), survey.value.default_language) : t("surveys.collect.title")));
const alreadyAnswered = computed(() => channel.value === "internal" && !!survey.value?.one_response_per_person && !!survey.value.answered);
const dirty = computed(() => !done.value && Object.keys(answers.value).length > 0);
usePageTitle(title);
useUnsavedGuard(dirty);

async function load() {
  state.value = "loading";
  try {
    const collector = await ready();
    const found = collector ? await collector.find(surveyId) : null;
    if (!found || !collector) return void (state.value = "missing");
    survey.value = found;
    channel.value = found.modes.includes("field") ? "field" : "internal";
    const mine = uiSurveyLang(locale.value);
    lang.value = found.languages.includes(mine) ? mine : found.default_language;
    const editing = collector.entries.value.find((e) => e.client_uuid === route.query.edit);
    if (editing) {
      replaces = editing.client_uuid;
      answers.value = answersOf(editing);
      lang.value = editing.response.language;
      channel.value = editing.response.channel;
      link.value.location_label = editing.response.location_label ?? "";
      if (editing.question_key) serverErrors.value = { [editing.question_key]: api.resolveError({ detail: editing.error }) };
    }
    state.value = "ready";
  } catch (err) {
    loadError.value = online.value ? api.resolveError(err) : t("surveys.collect.notCached");
    state.value = "error";
  }
}
onMounted(load);

async function submit(visible: Answers) {
  const collector = await ready();
  if (!survey.value || !collector) return;
  submitting.value = true;
  formError.value = "";
  serverErrors.value = {};
  const field = channel.value === "field";
  const entry = await queuedFrom({
    survey: survey.value, channel: channel.value, language: lang.value, answers: visible, startedAt: startedAt.value,
    link: field ? { beneficiary_id: link.value.beneficiary?.id ?? null, household_id: link.value.beneficiary?.household_id ?? null, location_label: link.value.location_label.trim() } : {},
  });
  if (replaces) await collector.remove(replaces);
  replaces = null;
  await collector.enqueue(entry);
  await collector.sync();
  // A run that had already started before this entry was queued: one more, unless the network just failed.
  if (collector.entries.value.some((e) => e.client_uuid === entry.client_uuid && e.status === "queued") && !collector.lastError.value) await collector.sync();
  submitting.value = false;
  const after = collector.entries.value.find((e) => e.client_uuid === entry.client_uuid);
  if (after?.status === "failed") {
    // Refused while the form is still open: fix it here instead of in the queue.
    await collector.remove(entry.client_uuid);
    const message = api.resolveError({ detail: after.error });
    if (after.question_key) {
      serverErrors.value = { [after.question_key]: message };
      await renderer.value?.focusQuestion(after.question_key);
    } else formError.value = message;
    return;
  }
  follow(collector, entry.client_uuid);
  done.value = true;
}

function another() {
  answers.value = {};
  link.value = { beneficiary: null, location_label: link.value.location_label };
  startedAt.value = new Date().toISOString();
  done.value = false;
}
</script>

<template>
  <div class="mx-auto max-w-lg space-y-4">
    <PageHeader :title="title" :icon="ClipboardPen" back-to="/surveys/collect" />
    <UiSkeletonList v-if="state === 'loading'" :rows="4" />
    <EmptyState v-else-if="state === 'missing'" :icon="SearchX" :title="t('surveys.collect.missing')" />
    <UiErrorState v-else-if="state === 'error'" :message="loadError" @retry="load" />

    <UiCard v-else-if="survey && done" class="p-5">
      <SurveyThanks :text="localized(survey.thank_you, lang, survey.default_language)" :queued="waiting">
        <UiButton v-if="channel === 'field'" class="h-12" data-testid="survey-another" @click="another">{{ t("surveys.collect.another") }}</UiButton>
        <UiButton variant="outline" class="h-12" @click="navigateTo('/surveys/collect')">{{ t("surveys.collect.backToList") }}</UiButton>
      </SurveyThanks>
    </UiCard>

    <template v-else-if="survey">
      <div class="flex flex-wrap items-center gap-2">
        <SurveyLanguageSwitch v-model="lang" :languages="survey.languages" :label="t('surveys.collect.language')" />
        <div v-if="survey.modes.length > 1" role="group" :aria-label="t('surveys.collect.channel')" class="inline-flex rounded-xl border border-border bg-card p-1">
          <button v-for="mode in survey.modes" :key="mode" type="button" class="min-h-11 rounded-lg px-3 text-sm font-medium" :class="channel === mode ? 'bg-primary text-primary-foreground' : 'hover:bg-muted'" :aria-pressed="channel === mode" @click="channel = mode">
            {{ t(`surveys.collect.channelChoice.${mode}`) }}
          </button>
        </div>
      </div>
      <p v-if="survey.status === 'draft'" class="rounded-lg border border-warning-border bg-warning-surface px-3 py-2 text-sm text-warning">{{ t("surveys.collect.draftPreview") }}</p>
      <p v-if="localized(survey.description, lang, survey.default_language)" class="whitespace-pre-line text-sm text-muted-foreground" :dir="dirOfLang(lang)">{{ localized(survey.description, lang, survey.default_language) }}</p>
      <UiCard v-if="alreadyAnswered" class="p-5 text-center text-sm" data-testid="survey-already">{{ t("surveys.collect.alreadyAnswered") }}</UiCard>
      <UiCard v-else class="p-4 sm:p-5">
        <SurveyRenderer
          ref="renderer" v-model="answers" :definition="survey.version.definition" :lang="lang" :fallback-lang="survey.default_language"
          :submitting="submitting" :server-errors="serverErrors" allow-media @submit="submit"
        >
          <template #before-submit>
            <SurveyFieldLink v-if="channel === 'field'" v-model="link" :survey="survey" :online="online" />
            <p v-if="formError" class="rounded-lg bg-danger-surface px-3 py-2 text-sm text-danger" role="alert">{{ formError }}</p>
          </template>
        </SurveyRenderer>
      </UiCard>
    </template>
  </div>
</template>
