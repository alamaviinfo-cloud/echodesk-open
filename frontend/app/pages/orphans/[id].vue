<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Baby, ClipboardList, Footprints, FileText, GraduationCap, HeartPulse, History, Image, ListChecks, ShieldAlert, ShieldCheck, Users } from "lucide-vue-next";
import type { TabItem } from "~/components/ui/Tabs.vue";
import DetailShellFacts, { type DetailFact } from "~/components/DetailShellFacts.vue";
import type { OrphanDetail, OrphanSettings } from "~/types/orphans";
import type { EditGroup } from "~/utils/orphanEdit";
import { useOrphans } from "~/composables/useOrphans";
import { useCharityRecord } from "~/composables/useCharityRecord";
import { DELETABLE_STATUSES, statusFamily } from "~/utils/orphans";
import { NEXT_STEP_STATUSES } from "~/utils/orphanWorkflow";
import OrphanSummaryTab from "~/components/orphans/OrphanSummaryTab.vue";
import OrphanCareTab from "~/components/orphans/OrphanCareTab.vue";
import OrphanEducationTab from "~/components/orphans/OrphanEducationTab.vue";
import OrphanHealthTab from "~/components/orphans/OrphanHealthTab.vue";
import OrphanDocumentsTab from "~/components/orphans/OrphanDocumentsTab.vue";
import OrphanMediaTab from "~/components/orphans/OrphanMediaTab.vue";
import OrphanConsentsTab from "~/components/orphans/OrphanConsentsTab.vue";
import OrphanHistoryTab from "~/components/orphans/OrphanHistoryTab.vue";
import OrphanFileEditModal from "~/components/orphans/OrphanFileEditModal.vue";
import OrphanDecisionCard from "~/components/orphans/OrphanDecisionCard.vue";
import OrphanWorkflowActions from "~/components/orphans/OrphanWorkflowActions.vue";
import OrphanVisitsTab from "~/components/orphans/OrphanVisitsTab.vue";
import OrphanGoalsTab from "~/components/orphans/OrphanGoalsTab.vue";
import OrphanProtectionTab from "~/components/orphans/OrphanProtectionTab.vue";

// One child's file (`orphans.program`). Status changes go through the four-eyes workflow: the menu prepares, someone
// else decides on the card. The protection tab exists only for `orphans.protection` holders: for anyone else no tab,
// badge, count or request.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const route = useRoute();
const router = useRouter();
const charity = useCharity();
const orphans = useOrphans();

const orphanId = computed(() => String(route.params.id ?? ""));
const editing = ref<EditGroup | null>(null);
const accepted = ref<readonly string[] | null>(null);

// Tenant: the file is held to the charity it was read in
// (`useCharityRecord`). A switch drops it and closes the edit form in the same tick (the tabs, the decision card and
// their windows unmount with it), voids every read and action still out, and reads the id again in the new charity,
// where another charity's file is the error state in place: a read the switch started never navigates.
const file = useCharityRecord<OrphanDetail>({
  async read(charityId) {
    const answer = await api.get<OrphanDetail>(`/charities/${charityId}/orphans/${orphanId.value}`);
    if (accepted.value === null) {
      const settings = await api.get<OrphanSettings>(`/charities/${charityId}/orphans/settings`).catch(() => null);
      if (charityId === file.charityId.value) accepted.value = settings?.accepted_classes ?? null;
    }
    return answer;
  },
  onSwitch: () => {
    [editing.value, accepted.value] = [null, null];
  },
  onMissing(err) {
    if (err.status !== 404) return false;
    toast.error(api.resolveError(err));
    void router.replace("/orphans");
    return true;
  },
});
const orphan = file.record;
const loadError = computed(() => (file.state.value === "error" ? file.error.value : ""));
const load = () => file.load();
watch(orphanId, (id, before) => {
  if (id === before) return;
  [orphan.value, editing.value] = [null, null];
  void load();
});

const tabs = computed<TabItem[]>(() => [
  { key: "summary", label: t("orphans.tabs.summary"), icon: ClipboardList },
  { key: "care", label: t("orphans.tabs.care"), icon: Users },
  { key: "education", label: t("orphans.tabs.education"), icon: GraduationCap },
  { key: "documents", label: t("orphans.tabs.documents"), icon: FileText, count: orphan.value?.open_documents.length || undefined },
  { key: "media", label: t("orphans.tabs.media"), icon: Image },
  { key: "consents", label: t("orphans.tabs.consents"), icon: ShieldCheck, count: orphan.value?.open_consents.length || undefined },
]);
const protectionOfficer = computed(() => charity.hasPermission("orphans.protection"));
const moreTabs = computed<TabItem[]>(() => [
  { key: "visits", label: t("orphans.tabs.visits"), icon: Footprints },
  { key: "plan", label: t("orphans.tabs.plan"), icon: ListChecks },
  ...(protectionOfficer.value ? [{ key: "protection", label: t("orphans.tabs.protection"), icon: ShieldAlert }] : []),
  ...(orphan.value?.can.health ? [{ key: "health", label: t("orphans.tabs.health"), icon: HeartPulse }] : []),
  { key: "history", label: t("orphans.tabs.history"), icon: History },
]);
const facts = computed<DetailFact[]>(() => {
  const o = orphan.value;
  if (!o) return [];
  return [
    { label: t("orphans.fields.file_number"), value: o.file_number },
    { label: t("orphans.fields.orphan_class"), value: t(`orphans.classes.${o.orphan_class}`) },
  ];
});
// The step the file waits for, under its name (a candidate needs its first home visit before anything else).
const nextStep = computed(() => (orphan.value && NEXT_STEP_STATUSES.includes(orphan.value.status) ? t(`orphans.workflow.next.${orphan.value.status}`) : undefined));
const canDelete = computed(() => !!orphan.value && charity.hasPermission("orphans.edit") && DELETABLE_STATUSES.includes(orphan.value.status));

/** An edit that answers after a switch (or for another file) is dropped: it never opens over the new charity's page. */
function saved(next: OrphanDetail) {
  if (next.id !== orphan.value?.id) return;
  orphan.value = next;
  editing.value = null;
}

// Deleting acts only in the organization it was asked in: a switch while the confirm is open, or before the answer,
// ends it (`mark()` / `owned()`).
async function remove() {
  const target = orphan.value;
  const owned = file.mark();
  if (!target) return;
  const asked = await dialog.confirm({ message: t("orphans.detail.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject: target.file_number });
  if (!asked || !owned()) return;
  try {
    await orphans.remove(target.id);
    if (!owned()) return;
    toast.success(t("orphans.detail.deleted"));
    void router.push("/orphans");
  } catch (err) {
    if (owned()) toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div>
    <UiErrorState v-if="loadError && !orphan" :message="loadError" @retry="load" />
    <UiSkeletonList v-else-if="!orphan" :rows="6" variant="list" />
    <DetailShell
      v-else
      :title="orphan.full_name"
      :description="nextStep"
      :echo-id="orphan.id"
      :icon="Baby"
      back-to="/orphans"
      :back-label="t('orphans.title')"
      :status="{ family: statusFamily(orphan.status), label: t(`orphans.statuses.${orphan.status}`) }"
      :facts="facts"
      :tabs="tabs"
      :more-tabs="moreTabs"
      more-in-place
      id-prefix="orphan"
    >
      <template #menu>
        <OrphanWorkflowActions :orphan="orphan" :can-delete="canDelete" @changed="load" @remove="remove" />
      </template>
      <template #facts>
        <DetailShellFacts :status="{ family: statusFamily(orphan.status), label: t(`orphans.statuses.${orphan.status}`) }" :facts="facts" />
        <div v-if="orphan.pending_decision" class="mb-v2-16" data-testid="orphan-pending-decision">
          <OrphanDecisionCard :key="orphan.pending_decision.id" :decision="orphan.pending_decision" phone-fold @changed="load" />
        </div>
      </template>
      <template #tab-summary><OrphanSummaryTab :orphan="orphan" @edit="editing = $event" @saved="saved" /></template>
      <template #tab-care><OrphanCareTab :orphan="orphan" @edit="editing = $event" /></template>
      <template #tab-education><OrphanEducationTab :orphan="orphan" @edit="editing = $event" /></template>
      <template #tab-health><OrphanHealthTab :orphan-id="orphan.id" :can-edit="orphan.can.edit" /></template>
      <template #tab-documents><OrphanDocumentsTab :orphan-id="orphan.id" :can-edit="orphan.can.edit" :can-open="orphan.can.identity" @changed="load" /></template>
      <template #tab-media><OrphanMediaTab :orphan-id="orphan.id" :can-edit="orphan.can.edit" @changed="load" /></template>
      <template #tab-consents>
        <OrphanConsentsTab :orphan-id="orphan.id" :can-edit="orphan.can.edit" :birth="{ date: orphan.birth_date, estimated: orphan.birth_date_estimated }" @changed="load" />
      </template>
      <template #tab-visits><OrphanVisitsTab :orphan="orphan" @changed="load" /></template>
      <template #tab-plan><OrphanGoalsTab :orphan="orphan" /></template>
      <template v-if="protectionOfficer" #tab-protection><OrphanProtectionTab :orphan="orphan" /></template>
      <template #tab-history><OrphanHistoryTab :orphan-id="orphan.id" /></template>
    </DetailShell>
    <template v-if="orphan">
      <OrphanFileEditModal :orphan="orphan" :group="editing" :accepted="accepted" @saved="saved" @close="editing = null" />
    </template>
  </div>
</template>
