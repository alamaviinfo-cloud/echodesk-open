<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ClipboardCheck, ClipboardList, Download, FileUp, Map as MapIcon, Plus, Smartphone, Target } from "lucide-vue-next";
import type { AssessmentRound } from "~/types/assessments";
import type { TabItem } from "~/components/ui/Tabs.vue";
import { listFiltersFrom, useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { useQueryFilters } from "~/composables/useQueryFilters";
import AssessmentExportDialog from "~/components/assessments/AssessmentExportDialog.vue";
import AssessmentImport from "~/components/assessments/AssessmentImport.vue";
import AssessmentList from "~/components/assessments/AssessmentList.vue";
import AssessmentNeedsMap from "~/components/assessments/AssessmentNeedsMap.vue";
import AssessmentRounds from "~/components/assessments/AssessmentRounds.vue";
import AssessmentCamPanel from "~/components/assessments/cam/AssessmentCamPanel.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";

// Household needs assessments (beneficiaries module): list, rounds, needs map, import.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const charity = useCharity();
const assessments = useAssessmentsApi();
usePageTitle(computed(() => t("assessments.title")));

const canCollect = computed(() => charity.hasPermission("assessments.collect") || charity.hasPermission("assessments.manage"));
const canManage = computed(() => charity.hasPermission("assessments.manage"));
const TABS = ["list", "rounds", "needs", "import"] as const;
type TabKey = (typeof TABS)[number];
const tabKeys = computed(() => TABS.filter((key) => key !== "import" || canManage.value));
const tab = useRouteTab<TabKey>("tab", "list", tabKeys);
const tabs = computed<TabItem[]>(() => [
  { key: "list", label: t("assessments.tabs.list"), icon: ClipboardList },
  { key: "rounds", label: t("assessments.tabs.rounds"), icon: Target },
  { key: "needs", label: t("assessments.tabs.needs"), icon: MapIcon },
  ...(canManage.value ? [{ key: "import", label: t("assessments.tabs.import"), icon: FileUp }] : []),
]);

const rounds = ref<AssessmentRound[]>([]);
const roundsLoading = ref(true);
const roundsError = ref<string | null>(null);
const list = ref<InstanceType<typeof AssessmentList> | null>(null);
const exporting = ref(false);
// A list row opens the version beside the list. The panel is made once
// with the page, never mid-switch: a panel made while a switch runs would find the old charity's history mark and
// navigate (`drop()`), cancelling a `?charity=` link; and the list tab may mount during a switch (a tab the new role lacks).
const listIds = ref<string[]>([]);
const panel = useRecordPanel({ ids: () => listIds.value });
const listFilters = useQueryFilters(["q", "round", "region", "community", "intervention", "todo", "review"]);

const charityId = computed(() => charity.current.value?.id ?? "");
// Tenant: a switch drops the previous charity's rounds and closes
// the export form in the same tick and voids rounds reads still out (`ticket`); the rounds, needs map and import tabs and
// the export form are keyed by the charity (a round form, an import start over). The list is
// not keyed (its rows are the panel's ↑/↓; it empties itself in the same tick). The new
// rounds are read in the normal flush below (this watcher reads no permission).
let ticket = 0;
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  ticket++;
  [rounds.value, roundsError.value, roundsLoading.value, exporting.value] = [[], null, true, false];
}, { flush: "sync" });

async function loadRounds() {
  if (!charityId.value) return;
  const asked = ticket;
  try {
    const found = await assessments.rounds();
    if (asked !== ticket) return;
    rounds.value = found;
    roundsError.value = null;
  } catch (err) {
    if (asked === ticket) roundsError.value = assessments.resolveError(err);
  } finally {
    if (asked === ticket) roundsLoading.value = false;
  }
}
watch(charityId, loadRounds, { immediate: true });
usePageRefresh(async () => {
  await loadRounds();
  await list.value?.reload();
});
</script>

<template>
  <div>
    <PageHeader :title="t('assessments.title')" :description="t('assessments.subtitle')" :icon="ClipboardCheck">
      <template #actions>
        <UiActionBar primary="new">
          <UiButton v-if="canCollect" key="collect" variant="outline" data-testid="assessments-collect" @click="navigateTo('/assessments/collect')">
            <Smartphone class="size-4" aria-hidden="true" /> {{ t("assessments.actions.collect") }}
          </UiButton>
          <UiButton v-if="canManage" key="export" variant="outline" data-testid="assessments-export" @click="exporting = true">
            <Download class="size-4" aria-hidden="true" /> {{ t("assessments.actions.export") }}
          </UiButton>
          <UiButton v-if="canCollect" key="new" data-testid="assessments-new" @click="navigateTo('/assessments/new')">
            <Plus class="size-4" aria-hidden="true" /> {{ t("assessments.actions.new") }}
          </UiButton>
        </UiActionBar>
      </template>
    </PageHeader>
    <UiTabs v-model="tab" :tabs="tabs" id-prefix="assessments" class="mb-v2-16" />
    <div :id="`assessments-panel-${tab}`" role="tabpanel" :aria-labelledby="`assessments-tab-${tab}`">
      <AssessmentList v-if="tab === 'list'" ref="list" :rounds="rounds" :panel="panel" @ids="listIds = $event" />
      <AssessmentRounds v-else-if="tab === 'rounds'" :key="`rounds-${charityId}`" :rounds="rounds" :loading="roundsLoading" :error="roundsError" @changed="loadRounds" @retry="loadRounds" />
      <AssessmentNeedsMap v-else-if="tab === 'needs'" :key="`needs-${charityId}`" :rounds="rounds" />
      <AssessmentImport v-else-if="tab === 'import'" :key="`import-${charityId}`" :rounds="rounds" @imported="loadRounds" />
    </div>
    <AssessmentCamPanel :panel="panel" />
    <AssessmentExportDialog v-if="canManage" :key="`export-${charityId}`" :open="exporting" :filters="listFiltersFrom(listFilters)" @close="exporting = false" />
  </div>
</template>
