<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ChevronLeft, ChevronRight } from "lucide-vue-next";
import type { AssessmentPage, AssessmentRound, AssessmentSummary } from "~/types/assessments";
import { listFiltersFrom, useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { useQueryFilters } from "~/composables/useQueryFilters";
import { CHOICES } from "~/utils/assessments/choices";
import type { DataListColumn } from "~/utils/dataList";
import { activeFilterCount, type FilterDef } from "~/utils/filterBar";
import type { RecordPanel } from "~/composables/useRecordPanel";

/**
 * "Assessments": the newest version of every household, filtered in the URL (round, region, community,
 * intervention, "To complete" = consent missing, "Waiting for review" roster rows, search), 50 a page. In the glass design a
 * row opens the page's record panel (`panel`, `?item=`); `ids` reports the rows on screen for its ↑/↓.
 */
const props = defineProps<{ rounds: AssessmentRound[]; panel?: RecordPanel }>();
const emit = defineEmits<{ ids: [ids: string[]] }>();
const { t } = useI18n();
const fmt = useFormat();
const assessments = useAssessmentsApi();
const charity = useCharity();
const filters = useQueryFilters(["q", "round", "region", "community", "intervention", "todo", "review"]);
const page = useRouteTab<string>("page", "1");
const data = ref<AssessmentPage | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);
const region = ref(String(filters.value.region ?? ""));
const community = ref(String(filters.value.community ?? ""));
let seq = 0;
watch(() => data.value?.results, (rows) => emit("ids", (rows ?? []).map((row) => row.id)), { immediate: true });
let timer: ReturnType<typeof setTimeout> | null = null;

// The intervention box only says "Hepsi" until one is chosen: both boxes keep their label in sight.
const filterDefs = computed<FilterDef[]>(() => [
  { type: "select", key: "round", label: t("assessments.list.round"), placeholder: t("assessments.list.allRounds"), labelled: true, options: props.rounds.map((r) => ({ value: r.id, label: `${r.code_prefix} · ${r.name}` })) },
  { type: "select", key: "intervention", label: t("assessments.list.intervention"), placeholder: t("assessments.list.anyIntervention"), labelled: true, options: CHOICES.interventions.map((key) => ({ value: key, label: t(`assessments.choices.interventions.${key}`) })) },
  { type: "chips", key: "todo", label: t("assessments.list.todo"), options: [{ value: "1", label: t("assessments.list.todoChip") }] },
  { type: "chips", key: "review", label: t("assessments.list.review"), options: [{ value: "1", label: t("assessments.list.reviewChip") }] },
]);
const filtered = computed(() => activeFilterCount(filterDefs.value, filters.value) > 0 || !!filters.value.q || !!filters.value.region || !!filters.value.community);
const query = computed(() => ({ ...listFiltersFrom(filters.value), page: Number(page.value) > 1 ? Number(page.value) : undefined }));

const household = (row: AssessmentSummary) => [row.household.code, row.head_full_name || row.household.head_name].filter(Boolean).join(" · ") || "—";
const columns = computed<DataListColumn<AssessmentSummary>[]>(() => [
  { key: "code", label: t("assessments.list.code"), role: "primary", class: "font-mono" },
  { key: "household", label: t("assessments.list.household"), role: "secondary", value: household },
  { key: "round", label: t("assessments.list.round"), hideBelow: "lg", value: (row) => row.round.name },
  { key: "place", label: t("assessments.list.place"), value: (row) => row.region || row.city || null },
  { key: "visit_date", label: t("assessments.list.visitDate"), hideBelow: "lg", value: (row) => (row.visit_date ? fmt.date(row.visit_date, "short") : null) },
  { key: "total_members", label: t("assessments.list.members"), numeric: true, align: "end", value: (row) => row.total_members ?? (row.member_count || null) },
  { key: "state", label: t("assessments.list.state"), value: () => null },
]);

async function load() {
  if (!charity.current.value?.id) return;
  const id = ++seq;
  loading.value = true;
  try {
    const result = await assessments.list(query.value);
    if (id !== seq) return;
    data.value = result;
    error.value = null;
  } catch (err) {
    if (id === seq) error.value = assessments.resolveError(err);
  } finally {
    if (id === seq) loading.value = false;
  }
}
// Tenant: a switch empties the rows and voids reads still out; the read below runs in the normal flush.
watch(() => charity.current.value?.id, (id, before) => {
  if (before && id !== before) [seq, data.value, error.value, loading.value] = [seq + 1, null, null, true];
}, { flush: "sync" });
watch([() => JSON.stringify(query.value), () => charity.current.value?.id], load, { immediate: true });

function setText(key: "region" | "community", value: string) {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    const next = { ...filters.value };
    if (value.trim()) next[key] = value.trim();
    else delete next[key];
    filters.value = next;
  }, 400);
}
watch(region, (value) => setText("region", value));
watch(community, (value) => setText("community", value));
onBeforeUnmount(() => timer && clearTimeout(timer));

const pages = computed(() => (data.value ? Math.max(1, Math.ceil(data.value.count / data.value.page_size)) : 1));
const range = computed(() => {
  if (!data.value?.count) return null;
  const from = (data.value.page - 1) * data.value.page_size + 1;
  return { from, to: Math.min(data.value.count, from + data.value.results.length - 1), count: data.value.count };
});
const goPage = (n: number) => void (page.value = String(n));
function clearAll() {
  region.value = "";
  community.value = "";
  filters.value = {};
}
defineExpose({ reload: load });
</script>

<template>
  <div class="space-y-v2-16">
    <UiFilterBar v-model="filters" :filters="filterDefs" :search-placeholder="t('assessments.list.search')">
      <template #filters>
        <UiInput v-model="region" class="w-auto min-w-[9rem]" :placeholder="t('assessments.list.region')" :aria-label="t('assessments.list.region')" />
        <UiInput v-model="community" class="w-auto min-w-[9rem]" :placeholder="t('assessments.list.community')" :aria-label="t('assessments.list.community')" />
      </template>
    </UiFilterBar>
    <UiDataList
      :rows="data?.results ?? []"
      :columns="columns"
      row-key="id"
      :label="t('assessments.tabs.list')"
      :row-to="(row: AssessmentSummary) => `/assessments/${row.id}`"
      :panel="panel"
      :loading="loading && !data"
      :error="error"
      :retrying="loading"
      :filtered="filtered"
      :empty-title="t('assessments.list.empty')"
      :empty-description="t('assessments.list.emptyHint')"
      :total="data?.count"
      @retry="load"
      @clear-filters="clearAll"
    >
      <template #cell-code="{ row }">
        {{ row.code }} <span v-if="row.version > 1" class="text-v2-caption text-v2-muted">v{{ row.version }}</span>
      </template>
      <template #cell-state="{ row }">
        <span class="flex flex-wrap gap-v2-4">
          <UiStatusBadge v-if="!row.consent_given" family="waiting" :label="t('assessments.list.consentMissing')" />
          <UiStatusBadge v-if="row.review_count" family="problem" :label="t('assessments.list.reviewCount', { n: row.review_count }, row.review_count)" />
          <UiStatusBadge v-if="row.possible_duplicate" family="problem" :label="t('assessments.list.possibleDuplicate')" />
        </span>
      </template>
    </UiDataList>
    <nav v-if="pages > 1 && range" class="flex items-center justify-end gap-v2-8 text-sm" :aria-label="t('assessments.list.pages')">
      <span class="tabular-nums text-v2-muted">{{ t("assessments.list.range", { from: range.from, to: range.to, count: range.count }) }}</span>
      <UiIconButton :label="t('assessments.list.prev')" :disabled="Number(page) <= 1" @click="goPage(Number(page) - 1)"><ChevronLeft class="size-4 rtl:-scale-x-100" /></UiIconButton>
      <UiIconButton :label="t('assessments.list.next')" :disabled="Number(page) >= pages" @click="goPage(Number(page) + 1)"><ChevronRight class="size-4 rtl:-scale-x-100" /></UiIconButton>
    </nav>
  </div>
</template>
