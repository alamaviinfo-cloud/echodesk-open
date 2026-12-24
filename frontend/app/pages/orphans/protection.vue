<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Plus, ShieldAlert } from "lucide-vue-next";
import type { ConcernStatus, ProtectionConcern } from "~/types/orphanWorkflow";
import { useOrphanProtection } from "~/composables/useOrphanProtection";
import { usePageRefresh } from "~/composables/usePageRefresh";
import { CONCERN_STATUSES, concernOrder } from "~/utils/orphanProtection";
import { useRecordPanel } from "~/composables/useRecordPanel";
import OrphanConcernList from "~/components/orphans/OrphanConcernList.vue";

// Protection records: the protection officers' own page (`orphans.protection`, route guard in the page registry; the
// menu shows it only to them). Every list read is written to the track's access log on the server.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const protection = useOrphanProtection();
usePageTitle(computed(() => t("orphans.protection.title")));

const charityId = computed(() => charity.current.value?.id ?? "");
const status = ref<ConcernStatus | "">("");
const rows = ref<ProtectionConcern[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const adding = ref(false);
const statusOptions = computed(() => [
  { value: "", label: t("orphans.protection.all") },
  ...CONCERN_STATUSES.map((value) => ({ value, label: t(`orphans.protection.statuses.${value}`) })),
]);

let seq = 0;
async function load() {
  if (!charityId.value) return;
  const at = ++seq;
  // Switched to an organization where I am not an officer: the other one's records leave the screen at once.
  if (!protection.allowed()) return void ([rows.value, state.value] = [[], "ready"]);
  try {
    const answer = await protection.list(status.value || undefined);
    if (at !== seq) return;
    rows.value = answer;
    state.value = "ready";
  } catch (err) {
    if (at !== seq) return;
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
// Tenant: a switch drops the previous charity's records and closes
// the new-record form in the same tick, and voids reads still out (newest read wins); the list and its windows are
// keyed by the charity, so an edit, follow-up or close form never stays open over another charity's address. The
// permission is read in the normal flush, after the switch set it.
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  seq++;
  [rows.value, state.value, error.value, adding.value] = [[], "loading", "", false];
}, { flush: "sync" });
watch([charityId, status], load, { immediate: true });
onBeforeUnmount(() => seq++);

// Rows open the record beside the list (`?item=`, ↑/↓ through the rows on screen). Made once at mount.
const panel = useRecordPanel({ ids: () => [...rows.value].sort(concernOrder).map((c) => c.id) });
// The panel reads only while this charity's list is on screen: in the tick of a switch (also A → B → A) the old list's
// panel never reads, so one open is one access-log row.
const listReady = () => state.value === "ready";
usePageRefresh(load);

function changed(concern: ProtectionConcern) {
  const fits = !status.value || concern.status === status.value;
  const rest = rows.value.filter((c) => c.id !== concern.id);
  rows.value = fits ? [concern, ...rest] : rest;
}
</script>

<template>
  <div class="space-y-v2-16">
    <PageHeader :title="t('orphans.protection.title')" :description="t('orphans.protection.subtitle')" :icon="ShieldAlert" back-to="/orphans" :back-label="t('orphans.title')">
      <template v-if="protection.allowed()" #actions>
        <UiButton data-testid="concern-new" @click="adding = true"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.protection.new") }}</UiButton>
      </template>
    </PageHeader>
    <p class="text-v2-body-sm text-v2-muted">{{ t("orphans.protection.sealedNote") }}</p>
    <div class="max-w-xs">
      <UiSelect :model-value="status" :options="statusOptions" :aria-label="t('orphans.protection.fields.status')" data-testid="concern-status-filter" @update:model-value="status = $event as ConcernStatus | ''" />
    </div>
    <UiSkeletonList v-if="state === 'loading'" variant="cards" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" :message="error || t('orphans.protection.loadFailed')" @retry="load" />
    <OrphanConcernList v-else :key="charityId" v-model:adding="adding" :concerns="rows" :empty-title="t('orphans.protection.empty')" :panel="charityId ? panel : null" :live="listReady" @changed="changed" />
  </div>
</template>
