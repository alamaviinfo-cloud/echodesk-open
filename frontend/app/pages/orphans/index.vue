<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Baby, ClipboardList, Download, FileSpreadsheet, ListOrdered, Plus, Scale, Settings, ShieldAlert, SlidersHorizontal } from "lucide-vue-next";
import type { OrphanRow, PersonRef } from "~/types/orphans";
import type { FilterModel } from "~/utils/filterBar";
import { useOrphans } from "~/composables/useOrphans";
import { useQueryFilters } from "~/composables/useQueryFilters";
import { usePageRefresh } from "~/composables/usePageRefresh";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { ARRAY_FILTER_KEYS, LIST_QUERY_KEYS, filtersFromModel } from "~/utils/orphans";
import OrphanFilterBar from "~/components/orphans/OrphanFilterBar.vue";
import { useOrphanCustomFields } from "~/composables/useOrphanCustomFields";
import OrphanList from "~/components/orphans/OrphanList.vue";
import OrphanSavedViews from "~/components/orphans/OrphanSavedViews.vue";
import OrphanOpenItems from "~/components/orphans/OrphanOpenItems.vue";
import OrphanExportModal from "~/components/orphans/OrphanExportModal.vue";
import OrphanCamPanel from "~/components/orphans/cam/OrphanCamPanel.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";

// The programme's child files (`orphans.program`).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const router = useRouter();
const charity = useCharity();
const orphans = useOrphans();
usePageTitle(computed(() => t("orphans.title")));

const PAGE_SIZE = 50;
const charityId = computed(() => charity.current.value?.id ?? "");
const can = (permission: string) => charity.hasPermission(permission);
const program = computed(() => can("orphans.program"));
const canCreate = computed(() => program.value && can("orphans.edit"));
const canImport = computed(() => program.value && can("orphans.edit") && can("orphans.import"));
const canExport = computed(() => program.value && can("orphans.export"));
// The programme's other screens. Protection only for protection officers: nobody else sees that it exists.
const DECISION_COUNT_LIMIT = 200;
const decisions = useOrphanDecisions();
const pendingDecisions = ref(0);
// Side reads (decision count, worker list) carry the charity switch count they started at: a late answer of the
// previous charity is dropped.
let switches = 0;
async function loadPending() {
  if (!charityId.value || !program.value) return;
  const at = switches;
  const open = await decisions.list({ outcome: "pending", limit: DECISION_COUNT_LIMIT }).catch(() => null);
  if (at === switches) pendingDecisions.value = open?.length ?? 0;
}
watch(charityId, loadPending, { immediate: true });
const links = computed(() => [
  { key: "decisions", to: "/orphans/decisions", icon: Scale, show: program.value, count: pendingDecisions.value },
  { key: "waiting", to: "/orphans/waiting", icon: ListOrdered, show: program.value },
  { key: "visits", to: "/orphans/visits", icon: ClipboardList, show: program.value },
  { key: "protection", to: "/orphans/protection", icon: ShieldAlert, show: can("orphans.protection") },
  { key: "fields", to: "/orphans/fields", icon: SlidersHorizontal, show: program.value },
].filter((link) => link.show));

const TABS = ["files", "open"] as const;
const tab = useRouteTab<(typeof TABS)[number]>("tab", "files", TABS);
const tabs = computed(() => [{ key: "files", label: t("orphans.list.files") }, { key: "open", label: t("orphans.openItems.title") }]);
const { fields: customFields } = useOrphanCustomFields();
const filters = useQueryFilters([...LIST_QUERY_KEYS], { arrays: [...ARRAY_FILTER_KEYS] });

const rows = ref<OrphanRow[]>([]);
const total = ref(0);
const page = ref(1);
const loading = ref(true);
const loadingMore = ref(false);
const error = ref<string | null>(null);
const workers = ref<PersonRef[]>([]);
const exporting = ref(false);
const filtered = computed(() => Object.keys(filtersFromModel(filters.value)).length > 0);
// With no file at all the filters have nothing to narrow; the empty state comes first.
const noFiles = computed(() => !loading.value && !error.value && !filtered.value && total.value === 0);

let seq = 0;
async function load() {
  if (!charityId.value) return;
  const id = ++seq;
  loading.value = true;
  try {
    const answer = await orphans.list({ ...filtersFromModel(filters.value), page: 1, page_size: PAGE_SIZE });
    if (id !== seq) return;
    rows.value = answer.items;
    total.value = answer.total;
    page.value = 1;
    error.value = null;
  } catch (err) {
    if (id === seq) error.value = api.resolveError(err);
  } finally {
    if (id === seq) loading.value = false;
  }
}

async function loadMore() {
  const id = seq;
  loadingMore.value = true;
  try {
    const answer = await orphans.list({ ...filtersFromModel(filters.value), page: page.value + 1, page_size: PAGE_SIZE });
    if (id !== seq) return;
    rows.value = [...rows.value, ...answer.items];
    total.value = answer.total;
    page.value += 1;
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    loadingMore.value = false;
  }
}

watch([charityId, () => JSON.stringify(filters.value)], load, { immediate: true });
usePageRefresh(load);
watch(charityId, async (id) => {
  const at = switches;
  const answer = id && program.value && can("members.view") ? await orphans.workers().catch(() => []) : [];
  if (at === switches) workers.value = answer;
}, { immediate: true });

// Tenant: a switch of organization drops the files, the worker list and the decision count and closes
// the export form in the same tick and voids every read still out; the new charity's reads run in the normal flush.
// The open-items tab, saved views and the export form are keyed by the charity.
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  seq++;
  switches++;
  [rows.value, total.value, page.value, loading.value, error.value] = [[], 0, 1, true, null];
  [workers.value, pendingDecisions.value, exporting.value] = [[], 0, false];
}, { flush: "sync" });
onBeforeUnmount(() => { seq++; switches++; });

// A row opens the file beside the list (`?item=`), ↑/↓ through the rows on screen.
// Made once at mount, never inside a switch.
const panel = useRecordPanel({ ids: () => rows.value.map((row) => row.id) });

const clearFilters = () => (filters.value = {});
const applyView = (model: FilterModel) => (filters.value = model);
</script>

<template>
  <div>
    <PageHeader :title="t('orphans.title')" :description="t('orphans.subtitle')" :icon="Baby">
      <template #actions>
        <UiActionBar primary="new" :wide-keep="1">
          <UiButton v-if="canImport" key="import" variant="outline" data-testid="orphans-import" @click="router.push('/orphans/import')"><FileSpreadsheet class="size-4" aria-hidden="true" /> {{ t("orphans.import.title") }}</UiButton>
          <UiButton v-if="canExport" key="export" variant="outline" data-testid="orphans-export" @click="exporting = true"><Download class="size-4" aria-hidden="true" /> {{ t("orphans.export.button") }}</UiButton>
          <UiButton v-if="can('orphans.settings')" key="settings" variant="outline" data-testid="orphans-settings" @click="router.push('/orphans/settings')"><Settings class="size-4" aria-hidden="true" /> {{ t("orphans.settings.title") }}</UiButton>
          <UiButton v-if="canCreate" key="new" data-testid="orphans-new" @click="router.push('/orphans/new')"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.new.button") }}</UiButton>
        </UiActionBar>
      </template>
    </PageHeader>

    <nav v-if="links.length" class="mb-v2-16 flex flex-wrap gap-v2-8" :aria-label="t('orphans.title')" data-testid="orphans-links">
      <NuxtLink
        v-for="link in links"
        :key="link.key"
        :to="link.to"
        class="inline-flex min-h-11 items-center gap-v2-8 rounded-full border border-v2-border bg-v2-surface px-v2-12 text-v2-body-sm text-v2-text transition-colors duration-150 hover:bg-v2-subtle"
        :data-testid="`orphans-link-${link.key}`"
      >
        <component :is="link.icon" class="size-4" aria-hidden="true" /> {{ t(`orphans.links.${link.key}`) }}
        <span v-if="'count' in link && link.count" class="rounded-full bg-v2-waiting-surface px-v2-8 text-v2-caption text-v2-waiting tabular-nums" data-testid="orphans-decisions-count">
          {{ link.count >= DECISION_COUNT_LIMIT ? `${DECISION_COUNT_LIMIT}+` : link.count }}
        </span>
      </NuxtLink>
    </nav>

    <UiTabs v-if="program" v-model="tab" :tabs="tabs" id-prefix="orphans" class="mb-v2-16" />
    <div :id="`orphans-panel-${tab}`" :role="program ? 'tabpanel' : undefined" :aria-labelledby="program ? `orphans-tab-${tab}` : undefined">
      <OrphanOpenItems v-if="program && tab === 'open'" :key="charityId" :charity-id="charityId" />
      <div v-else class="space-y-v2-12">
        <div v-if="!noFiles" class="flex flex-wrap items-start gap-v2-8" data-testid="orphans-filters">
          <OrphanFilterBar v-model="filters" :workers="workers" :custom-fields="customFields" class="min-w-0 flex-1" />
          <OrphanSavedViews :key="charityId" :charity-id="charityId" :model-value="filters" @apply="applyView" />
        </div>
        <OrphanList :rows="rows" :loading="loading" :error="error" :filtered="filtered" :total="total" :panel="panel" @retry="load" @clear-filters="clearFilters">
          <template #empty-actions>
            <UiButton v-if="canCreate" size="sm" @click="router.push('/orphans/new')"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.new.button") }}</UiButton>
          </template>
          <template #footer>
            <div v-if="rows.length < total" class="flex justify-center pt-v2-8">
              <UiButton variant="outline" size="sm" :loading="loadingMore" data-testid="orphans-more" @click="loadMore">{{ t("common.loadMore") }}</UiButton>
            </div>
          </template>
        </OrphanList>
      </div>
    </div>

    <OrphanExportModal v-if="canExport" :key="charityId" :open="exporting" :identity="can('orphans.identity')" @close="exporting = false" />
    <OrphanCamPanel v-if="charityId" :panel="panel" />
  </div>
</template>
