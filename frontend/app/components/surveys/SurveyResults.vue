<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { BarChart3, Download } from "lucide-vue-next";
import type { ResultsOut, SurveyFilters, SurveyOut } from "~/types/surveys";
import SurveyByDayChart from "~/components/surveys/SurveyByDayChart.vue";
import SurveyQuestionResult from "~/components/surveys/SurveyQuestionResult.vue";
import SurveyResultsFilters from "~/components/surveys/SurveyResultsFilters.vue";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { uiSurveyLang } from "~/utils/surveys/text";

/** "Results": filters, totals per channel and day, one card per question, CSV / Excel export (managers). */
const props = defineProps<{ survey: SurveyOut; filters: SurveyFilters; canManage: boolean }>();
const { t, locale } = useI18n();
const api = useSurveysApi();
const toast = useToast();
const fmt = useFormat();
const results = ref<ResultsOut | null>(null);
const state = ref<"loading" | "ready" | "error">("loading");
const exporting = ref<"csv" | "xlsx" | null>(null);
const lang = computed(() => {
  const mine = uiSurveyLang(locale.value);
  return props.survey.languages.includes(mine) ? mine : props.survey.default_language;
});
const filtered = computed(() => Object.keys(props.filters).length > 0);

async function load() {
  if (!results.value) state.value = "loading";
  try {
    results.value = await api.results(props.survey.id, props.filters);
    state.value = "ready";
  } catch {
    state.value = "error";
  }
}
watch(() => JSON.stringify(props.filters), load, { immediate: true });

async function exportAs(format: "csv" | "xlsx") {
  exporting.value = format;
  try {
    await api.exportFile(props.survey.id, props.filters, format);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    exporting.value = null;
  }
}
</script>

<template>
  <div class="space-y-4" data-testid="survey-results">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <SurveyResultsFilters :filters="filters" :options="results?.filter_options ?? null" :versions="results?.versions ?? survey.versions" />
      <div v-if="canManage" class="flex gap-2">
        <UiButton size="sm" variant="outline" :loading="exporting === 'csv'" data-testid="survey-export-csv" @click="exportAs('csv')"><Download class="size-4" aria-hidden="true" /> CSV</UiButton>
        <UiButton size="sm" variant="outline" :loading="exporting === 'xlsx'" data-testid="survey-export-xlsx" @click="exportAs('xlsx')"><Download class="size-4" aria-hidden="true" /> Excel</UiButton>
      </div>
    </div>

    <UiSkeletonList v-if="state === 'loading'" variant="cards" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" :message="t('surveys.results.loadFailed')" @retry="load" />
    <EmptyState v-else-if="results && !results.total" :variant="filtered ? 'filtered' : 'default'" :icon="BarChart3" :title="t(filtered ? 'surveys.results.noMatch' : 'surveys.results.empty')" @clear="Object.keys(filters).forEach((k) => delete filters[k as keyof SurveyFilters])" />
    <template v-else-if="results">
      <UiCard class="flex flex-wrap items-center gap-x-8 gap-y-3 p-4">
        <div>
          <p class="text-xs text-muted-foreground">{{ t("surveys.results.total") }}</p>
          <p class="text-2xl font-semibold tabular-nums">{{ fmt.number(results.total) }}</p>
        </div>
        <div v-for="(count, channel) in results.by_channel" :key="channel">
          <p class="text-xs text-muted-foreground">{{ t(`surveys.modes.${channel}`) }}</p>
          <p class="text-lg font-semibold tabular-nums">{{ fmt.number(count) }}</p>
        </div>
        <SurveyByDayChart class="min-w-0 flex-1" :days="results.by_day" />
      </UiCard>
      <div class="grid grid-cols-[repeat(auto-fill,minmax(min(22rem,100%),1fr))] items-start gap-3">
        <SurveyQuestionResult
          v-for="result in results.questions"
          :key="result.key"
          :result="result"
          :lang="lang"
          :fallback-lang="survey.default_language"
          :total="results.total"
        />
      </div>
    </template>
  </div>
</template>
