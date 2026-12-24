<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ClipboardPen, ListChecks, Plus, Search } from "lucide-vue-next";
import type { SurveyListItem, SurveyPurpose } from "~/types/surveys";
import SurveyCreateDialog from "~/components/surveys/SurveyCreateDialog.vue";
import { useSurveysApi } from "~/composables/useSurveysApi";
import { anyText, uiSurveyLang } from "~/utils/surveys/text";
import SurveyPanel from "~/components/surveys/cam/SurveyPanel.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";
import { SURVEY_FAMILY, surveyModeKeys } from "~/utils/surveys/status";

// Surveys: needs assessments, satisfaction and post-distribution monitoring, staff surveys.
definePageMeta({ middleware: "auth" });

const { t, locale } = useI18n();
const charity = useCharity();
const route = useRoute();
const router = useRouter();
const surveys = useSurveysApi();
const fmt = useFormat();
usePageTitle(computed(() => t("surveys.title")));

const STATUSES = ["all", "draft", "open", "closed"] as const;
const PURPOSES: ("all" | SurveyPurpose)[] = ["all", "needs_assessment", "satisfaction", "pdm", "internal", "other"];
const status = useRouteTab<(typeof STATUSES)[number]>("status", "all", STATUSES);
const purpose = useRouteTab<string>("purpose", "all", PURPOSES);
const search = ref("");
const items = ref<SurveyListItem[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const creating = ref(false);
const canManage = computed(() => charity.hasPermission("surveys.manage"));
const filtered = computed(() => status.value !== "all" || purpose.value !== "all" || !!search.value.trim());
const lang = computed(() => uiSurveyLang(locale.value));
let timer: ReturnType<typeof setTimeout> | null = null;
// A row opens the survey beside the list (`?item=`, ↑/↓ through the rows on screen); one ring + one line.
const panel = useRecordPanel({ ids: () => items.value.map((s) => s.id) });
const camLine = (item: SurveyListItem) => [t(`surveys.purposes.${item.purpose}`), ...surveyModeKeys(item).map((key) => t(key))].join(" · ");

async function load() {
  if (!charity.current.value?.id) return;
  if (!items.value.length) state.value = "loading";
  try {
    items.value = await surveys.list({
      status: status.value === "all" ? "" : status.value, purpose: purpose.value === "all" ? "" : purpose.value, q: search.value.trim(),
    });
    state.value = "ready";
  } catch {
    state.value = "error";
  }
}

watch([status, purpose], load);
watch(search, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(load, 300);
});
watch(() => charity.current.value?.id, load);
onMounted(() => {
  void load();
  if (route.query.new === "1" && canManage.value) {
    creating.value = true;
    void router.replace({ query: { ...route.query, new: undefined } });
  }
});
onBeforeUnmount(() => timer && clearTimeout(timer));
usePageRefresh(load);

function clearFilters() {
  status.value = "all";
  purpose.value = "all";
  search.value = "";
}

function onCreated(id: string) {
  creating.value = false;
  void navigateTo({ path: `/surveys/${id}`, query: { tab: "builder" } });
}
</script>

<template>
  <div>
    <PageHeader :title="t('surveys.title')" :description="t('surveys.subtitle')" :icon="ListChecks">
      <template #actions>
        <UiActionBar primary="create">
          <UiButton key="collect" variant="outline" @click="navigateTo('/surveys/collect')"><ClipboardPen class="size-4" aria-hidden="true" /> {{ t("surveys.collect.open") }}</UiButton>
          <UiButton v-if="canManage" key="create" data-testid="survey-new" @click="creating = true"><Plus class="size-4" aria-hidden="true" /> {{ t("surveys.create.button") }}</UiButton>
        </UiActionBar>
      </template>
    </PageHeader>

    <div class="mb-4 flex flex-wrap items-center gap-2">
      <div class="relative min-w-[12rem] flex-1">
        <Search class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
        <UiInput v-model="search" type="search" class="ps-9" :placeholder="t('surveys.search')" :aria-label="t('surveys.search')" />
      </div>
      <UiSelect v-model="status" class="w-auto" :aria-label="t('surveys.statusFilter')" :options="STATUSES.map((s) => ({ value: s, label: t(s === 'all' ? 'surveys.allStatuses' : `surveys.status.${s}`) }))" />
      <UiSelect v-model="purpose" class="w-auto" :aria-label="t('surveys.purpose')" :options="PURPOSES.map((p) => ({ value: p, label: t(p === 'all' ? 'surveys.allPurposes' : `surveys.purposes.${p}`) }))" />
    </div>

    <UiSkeletonList v-if="state === 'loading'" variant="cards" :rows="4" />
    <UiErrorState v-else-if="state === 'error'" :message="t('surveys.loadFailed')" @retry="load" />
    <EmptyState v-else-if="!items.length && filtered" variant="filtered" :title="t('surveys.noMatch')" @clear="clearFilters" />
    <EmptyState v-else-if="!items.length" :icon="ListChecks" :title="t('surveys.empty')" :description="t('surveys.emptyHint')" />
    <ul v-else class="grid grid-cols-[repeat(auto-fill,minmax(min(20rem,100%),1fr))] items-start gap-3" data-testid="survey-list">
      <li v-for="item in items" :key="item.id" class="relative space-y-2 rounded-card border border-border bg-card p-4 transition-colors duration-150 hover:bg-muted">
        <NuxtLink :to="panel.hrefFor(item.id)" class="block font-semibold leading-snug after:absolute after:inset-0" :aria-current="panel.id.value === item.id ? 'true' : undefined">{{ anyText(item.title, lang, item.default_language) }}</NuxtLink>
        <div class="flex flex-wrap items-center gap-x-v2-8 gap-y-v2-4 text-v2-body-sm text-v2-muted" data-testid="survey-cam-line">
          <UiStatusBadge :family="SURVEY_FAMILY[item.status]" :label="t(`surveys.status.${item.status}`)" />
          <span>{{ camLine(item) }}</span>
        </div>
        <p class="text-sm text-muted-foreground">
          <span class="font-semibold tabular-nums text-foreground">{{ t("surveys.responseCount", { n: item.response_count }, item.response_count) }}</span>
          <template v-if="item.last_response_at"> · {{ fmt.relative(item.last_response_at) }}</template>
          · v{{ item.version_number }}
        </p>
      </li>
    </ul>

    <SurveyPanel v-if="charity.current.value?.id" :panel="panel" :rows="items" />
    <SurveyCreateDialog v-if="canManage" :open="creating" @close="creating = false" @created="onCreated" />
  </div>
</template>
