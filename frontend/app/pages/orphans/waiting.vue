<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ListOrdered } from "lucide-vue-next";
import type { DataListColumn } from "~/utils/dataList";
import type { WaitingItem } from "~/types/orphanWorkflow";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { usePageRefresh } from "~/composables/usePageRefresh";
import { classWords } from "~/utils/orphans";
import OrphanCamPanel from "~/components/orphans/cam/OrphanCamPanel.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";

// The waiting list: accepted children whose support has not started, by score then time waited (the server's order;
// the score only suggests it).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const charity = useCharity();
const decisions = useOrphanDecisions();
usePageTitle(computed(() => t("orphans.waiting.title")));

const charityId = computed(() => charity.current.value?.id ?? "");
const items = ref<WaitingItem[]>([]);
const loading = ref(true);
const error = ref<string | null>(null);

let seq = 0;
async function load() {
  if (!charityId.value) return;
  const at = ++seq;
  loading.value = true;
  error.value = null;
  try {
    const answer = await decisions.waitingList();
    if (at !== seq) return;
    items.value = answer.items;
  } catch (err) {
    if (at === seq) error.value = api.resolveError(err);
  } finally {
    if (at === seq) loading.value = false;
  }
}
// Tenant: a switch of organization drops the previous one's queue in the same tick and
// voids the read still out.
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  seq++;
  [items.value, loading.value, error.value] = [[], true, null];
}, { flush: "sync" });
watch(charityId, load, { immediate: true });
onBeforeUnmount(() => seq++);

// A row opens the file beside the queue (`?item=`), ↑/↓ through the rows on screen. Made once at mount, never inside a switch.
const panel = useRecordPanel({ ids: () => items.value.map((row) => row.id) });
usePageRefresh(load);

const score = (row: WaitingItem) => (row.scored && row.score !== null ? fmt.number(row.score) : t("orphans.waiting.notScored"));
const waited = (row: WaitingItem) => (row.waiting_days === null ? "" : t("orphans.list.days", { n: row.waiting_days }, row.waiting_days));

const columns = computed<DataListColumn<WaitingItem>[]>(() => [
  { key: "rank", label: t("orphans.waiting.rank"), numeric: true, value: (r) => fmt.number(r.rank) },
  { key: "full_name", label: t("orphans.fields.child_name"), role: "primary" },
  { key: "file_number", label: t("orphans.fields.file_number"), role: "secondary", class: "font-mono" },
  { key: "score", label: t("orphans.waiting.score"), numeric: true, value: score },
  { key: "waiting_days", label: t("orphans.waiting.waited"), numeric: true, value: waited },
  { key: "orphan_class", label: t("orphans.fields.orphan_class"), hideBelow: "lg", value: (r) => classWords(t, r.orphan_class, r.classes) },
]);
</script>

<template>
  <div class="space-y-v2-16">
    <PageHeader :title="t('orphans.waiting.title')" :description="t('orphans.waiting.subtitle')" :icon="ListOrdered" back-to="/orphans" :back-label="t('orphans.title')" />
    <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.score.decidesNothing") }}</p>
    <UiDataList
      :rows="items"
      :columns="columns"
      row-key="id"
      :label="t('orphans.waiting.title')"
      :row-to="(row: WaitingItem) => `/orphans/${row.id}`"
      :panel="panel"
      :loading="loading"
      :error="error"
      :filtered="false"
      :total="items.length"
      :empty-title="t('orphans.waiting.empty')"
      :empty-description="t('orphans.waiting.emptyHint')"
      data-testid="waiting-list"
      @retry="load"
    />
    <OrphanCamPanel v-if="charityId" :panel="panel" />
  </div>
</template>
