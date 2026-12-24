<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, Table2 } from "lucide-vue-next";
import type { ResponsePage, SurveyFilters, SurveyOut, SurveyQuestion } from "~/types/surveys";
import UiDesktopOnly from "~/components/ui/DesktopOnly.vue";
import SurveyAnswerValue from "~/components/surveys/SurveyAnswerValue.vue";
import SurveyResponseDrawer from "~/components/surveys/SurveyResponseDrawer.vue";
import SurveyResultsFilters from "~/components/surveys/SurveyResultsFilters.vue";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { flatQuestions } from "~/utils/surveys/conditions";
import { localized, uiSurveyLang } from "~/utils/surveys/text";

/**
 * "Responses": every response as a row (columns: the questions of all versions), a row opens its detail. The grid is
 * desktop work: phones list the responses (when, who) and open the same detail.
 */
const props = defineProps<{ survey: SurveyOut; filters: SurveyFilters; canManage: boolean; openId: string | null }>();
const emit = defineEmits<{ changed: [] }>();
const { t, locale } = useI18n();
const api = useSurveysApi();
const fmt = useFormat();
const LIMIT = 25;
const page = ref<ResponsePage | null>(null);
const offset = ref(0);
const state = ref<"loading" | "ready" | "error">("loading");
const selected = ref<string | null>(props.openId);
const lang = computed(() => {
  const mine = uiSurveyLang(locale.value);
  return props.survey.languages.includes(mine) ? mine : props.survey.default_language;
});
/** Option labels for the table come from the current version (option values never change between versions). */
const questions = computed(() => new Map<string, SurveyQuestion>(flatQuestions(props.survey.version.definition).map((q) => [q.key, q])));
const filtered = computed(() => Object.keys(props.filters).length > 0);
const range = computed(() => (page.value ? { from: page.value.total ? offset.value + 1 : 0, to: offset.value + page.value.items.length, total: page.value.total } : null));

async function load() {
  if (!page.value) state.value = "loading";
  try {
    page.value = await api.responses(props.survey.id, props.filters, offset.value, LIMIT);
    state.value = "ready";
  } catch {
    state.value = "error";
  }
}
watch(() => JSON.stringify(props.filters), () => {
  offset.value = 0;
  void load();
}, { immediate: true });

function go(delta: number) {
  offset.value = Math.max(0, offset.value + delta * LIMIT);
  void load();
}
function onChanged() {
  void load();
  emit("changed");
}
const who = (row: ResponsePage["items"][number]) => row.respondent?.name || row.collector?.name || (row.channel === "public" ? t("surveys.responses.publicVisitor") : t("surveys.responses.anonymous"));
</script>

<template>
  <div class="space-y-3" data-testid="survey-responses">
    <SurveyResultsFilters :filters="filters" :options="null" :versions="survey.versions" />
    <UiSkeletonList v-if="state === 'loading'" variant="table" :rows="6" />
    <UiErrorState v-else-if="state === 'error'" :message="t('surveys.responses.loadFailed')" @retry="load" />
    <EmptyState v-else-if="page && !page.items.length" :variant="filtered ? 'filtered' : 'default'" :icon="Table2" :title="t(filtered ? 'surveys.results.noMatch' : 'surveys.results.empty')" @clear="Object.keys(filters).forEach((k) => delete filters[k as keyof SurveyFilters])" />
    <template v-else-if="page">
      <UiDesktopOnly test-id="survey-responses-desktop">
        <template #summary>
          <ul class="divide-y divide-v2-border rounded-v2-lg border border-v2-border bg-v2-surface" data-testid="survey-responses-list">
            <li v-for="row in page.items" :key="row.id" class="p-v2-12">
              <button type="button" class="text-start font-v2-strong text-v2-brand-text underline-offset-2 hover:underline" :data-open="row.id" @click="selected = row.id">{{ fmt.dateTime(row.submitted_at) }}</button>
              <p class="text-v2-body-sm text-v2-muted">{{ who(row) }} · {{ t(`surveys.modes.${row.channel}`) }}</p>
            </li>
          </ul>
        </template>
        <div class="overflow-x-auto rounded-card border border-border bg-card">
          <table class="min-w-full text-sm">
            <thead class="bg-surface-muted text-start text-xs text-muted-foreground">
              <tr>
                <th scope="col" class="whitespace-nowrap px-3 py-2 text-start font-medium">{{ t("surveys.responses.submitted") }}</th>
                <th scope="col" class="whitespace-nowrap px-3 py-2 text-start font-medium">{{ t("surveys.responses.who") }}</th>
                <th v-for="column in page.columns" :key="column.key" scope="col" class="min-w-[10rem] max-w-[16rem] px-3 py-2 text-start font-medium">
                  <span class="line-clamp-2">{{ localized(column.text, lang, survey.default_language) || column.key }}</span>
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-border">
              <tr v-for="row in page.items" :key="row.id" class="hover:bg-muted" :data-row="row.id">
                <td class="whitespace-nowrap px-3 py-2 align-top">
                  <button type="button" class="text-start font-medium text-primary underline-offset-2 hover:underline" :data-open="row.id" @click="selected = row.id">{{ fmt.dateTime(row.submitted_at) }}</button>
                  <p class="text-xs text-muted-foreground">{{ t(`surveys.modes.${row.channel}`) }} · v{{ row.version_number }}</p>
                </td>
                <td class="whitespace-nowrap px-3 py-2 align-top">{{ who(row) }}<p v-if="row.location_label" class="text-xs text-muted-foreground">{{ row.location_label }}</p></td>
                <td v-for="column in page.columns" :key="column.key" class="max-w-[16rem] px-3 py-2 align-top">
                  <SurveyAnswerValue :value="row.answers[column.key]" :type="column.type" :question="questions.get(column.key) ?? null" :lang="lang" :fallback-lang="survey.default_language" compact />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </UiDesktopOnly>
      <div v-if="range" class="flex items-center justify-between gap-2 text-sm text-muted-foreground">
        <span>{{ t("surveys.responses.range", range) }}</span>
        <div class="flex gap-1">
          <UiIconButton :label="t('surveys.responses.previous')" :disabled="offset === 0" @click="go(-1)"><ChevronLeft class="size-4 rtl:-scale-x-100" /></UiIconButton>
          <UiIconButton :label="t('surveys.responses.next')" :disabled="range.to >= range.total" @click="go(1)"><ChevronRight class="size-4 rtl:-scale-x-100" /></UiIconButton>
        </div>
      </div>
    </template>
    <SurveyResponseDrawer :survey="survey" :response-id="selected" :can-manage="canManage" :lang="lang" @close="selected = null" @changed="onChanged" />
  </div>
</template>
