<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { BarChart3, ListChecks, PencilRuler, Send, Table2 } from "lucide-vue-next";
import type { SurveyFilters, SurveyOut } from "~/types/surveys";
import SurveyBuilder from "~/components/surveys/SurveyBuilder.vue";
import SurveyResponses from "~/components/surveys/SurveyResponses.vue";
import SurveyResults from "~/components/surveys/SurveyResults.vue";
import SurveySettings from "~/components/surveys/SurveySettings.vue";
import SurveyStatusActions from "~/components/surveys/SurveyStatusActions.vue";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { anyText, uiSurveyLang } from "~/utils/surveys/text";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { SURVEY_FAMILY } from "~/utils/surveys/status";

// One survey: question design, distribution and settings, results and the response table (tabs in the URL).
definePageMeta({ middleware: "auth" });

const { t, locale } = useI18n();
const route = useRoute();
const charity = useCharity();
const api = useSurveysApi();
const surveyId = computed(() => String(route.params.id));
const survey = ref<SurveyOut | null>(null);
const state = ref<"loading" | "ready" | "missing" | "error">("loading");
const canManage = computed(() => charity.hasPermission("surveys.manage"));
const TABS = ["builder", "settings", "results", "responses"] as const;
const tab = useRouteTab<(typeof TABS)[number]>("tab", "results", TABS);
const tabs = computed(() => [
  { key: "builder", label: t("surveys.tabs.builder"), icon: PencilRuler },
  { key: "settings", label: t("surveys.tabs.settings"), icon: Send },
  { key: "results", label: t("surveys.tabs.results"), icon: BarChart3 },
  { key: "responses", label: t("surveys.tabs.responses"), icon: Table2, count: survey.value?.response_count || undefined },
]);
/** Shared by the results and the response table (and the export). */
const filters = reactive<SurveyFilters>({});
const title = computed(() => (survey.value ? anyText(survey.value.title, uiSurveyLang(locale.value), survey.value.default_language) : t("surveys.title")));
usePageTitle(title);

async function load() {
  if (!charity.current.value?.id) return;
  if (!survey.value) state.value = "loading";
  try {
    survey.value = await api.get(surveyId.value);
    state.value = "ready";
  } catch (err) {
    state.value = (err as { status?: number }).status === 404 ? "missing" : "error";
  }
}
watch([() => charity.current.value?.id, surveyId], () => {
  survey.value = null;
  void load();
}, { immediate: true });

function onDuplicated(id: string) {
  void navigateTo({ path: `/surveys/${id}`, query: { tab: "builder" } });
}
</script>

<template>
  <div>
    <UiSkeletonList v-if="state === 'loading'" :rows="4" />
    <EmptyState v-else-if="state === 'missing'" :icon="ListChecks" :title="t('surveys.notFound')" />
    <UiErrorState v-else-if="state === 'error'" :message="t('surveys.loadFailed')" @retry="load" />
    <template v-else-if="survey">
      <PageHeader :title="title" :icon="ListChecks" back-to="/surveys" :description="t(`surveys.purposes.${survey.purpose}`)">
        <template v-if="canManage" #actions>
          <SurveyStatusActions :survey="survey" @changed="survey = $event" @duplicated="onDuplicated" @deleted="navigateTo('/surveys')" />
        </template>
      </PageHeader>
      <div class="mb-3 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        <UiStatusBadge :family="SURVEY_FAMILY[survey.status]" :label="t(`surveys.status.${survey.status}`)" />
        <span>v{{ survey.version.number }}</span>
        <span>· {{ t("surveys.responseCount", { n: survey.response_count }, survey.response_count) }}</span>
      </div>
      <UiTabs v-model="tab" :tabs="tabs" id-prefix="survey" class="mb-4" />
      <div :id="`survey-panel-${tab}`" role="tabpanel" :aria-labelledby="`survey-tab-${tab}`">
        <SurveyBuilder v-if="tab === 'builder'" :survey="survey" :can-manage="canManage" @saved="survey = $event" />
        <SurveySettings v-else-if="tab === 'settings'" :survey="survey" :can-manage="canManage" @saved="survey = $event" />
        <SurveyResults v-else-if="tab === 'results'" :survey="survey" :filters="filters" :can-manage="canManage" />
        <SurveyResponses v-else :survey="survey" :filters="filters" :can-manage="canManage" :open-id="typeof route.query.response === 'string' ? route.query.response : null" @changed="load" />
      </div>
    </template>
  </div>
</template>
