<script setup lang="ts">
import { useOpenedOnce } from "~/composables/useOpenedOnce";
import { useHistoryUndo } from "~/composables/useHistoryUndo";
import {
  CheckSquare, ClipboardList, History, IdCard, Pencil, RefreshCw, Shuffle, Trash2,
} from "lucide-vue-next";
import PersonCard from "~/components/people/PersonCard.vue";
import VolunteerTabPanels from "~/components/volunteers/VolunteerTabPanels.vue";
import VolunteerDocumentsTab from "~/components/volunteers/VolunteerDocumentsTab.vue";
import { usePersonDocumentsTab } from "~/composables/usePersonDocumentsTab";
import type { DetailFact } from "~/components/DetailShellFacts.vue";
import type { ApiError, Team, Volunteer, VolunteerRole, VolunteerStatusLogEntry } from "~/types";
import type { TabItem } from "~/components/ui/Tabs.vue";
import type { VolunteerTransitionPayload } from "~/components/volunteers/VolunteerStatusTransitionModal.vue";
import { useVolunteerStatusRefresh } from "~/composables/useVolunteerStatusRefresh";
import { useRecordFieldSave } from "~/composables/useRecordFieldSave";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const fmt = useFormat();
const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const route = useRoute();
const router = useRouter();
const undo = useHistoryUndo();

const volunteerId = route.params.id as string;
const volunteer = ref<Volunteer | null>(null);
const statusLog = ref<VolunteerStatusLogEntry[]>([]);
const allRoles = ref<VolunteerRole[]>([]);
const allTeams = ref<Team[]>([]);
// Only the first load replaces the page with a skeleton; later refreshes keep it on screen.
const loading = ref(true);
const loadFailed = ref(false);
const showEdit = ref(false);
const editOpened = useOpenedOnce(() => showEdit.value);
const showTransition = ref(false);

const charityId = computed(() => charity.current.value?.id);
usePageTitle(computed(() => volunteer.value?.full_name || t("volunteers.title")));

const canEdit = computed(() => charity.hasPermission("volunteers.edit"));
const canDelete = computed(() => charity.hasPermission("volunteers.delete"));
const canChangeStatus = computed(
  () => charity.hasPermission("volunteers.change_status") || charity.hasPermission("volunteers.edit"),
);

const tabs = computed<TabItem[]>(() => [
  { key: "profile", label: t("volunteers.tabProfile"), icon: ClipboardList },
  { key: "identity", label: t("volunteers.identity.tab"), icon: IdCard },
  { key: "tasks", label: t("volunteers.tabTasks"), icon: CheckSquare },
  { key: "history", label: t("volunteers.tabHistory"), icon: History, count: statusLog.value.length || undefined },
]);

// The person card (components/people/PersonCard) with the summary first.
const panelTabs = computed<TabItem[]>(() => tabs.value.map((tab) => (tab.key === "profile" ? { ...tab, label: t("people.card.summary") } : tab)));
// The documents after the summary, only for those the server opens the files to.
const documentsTab = usePersonDocumentsTab("volunteer");
const cardTabs = computed<TabItem[]>(() => {
  const extra = documentsTab.tab.value;
  return extra ? [panelTabs.value[0]!, extra, ...panelTabs.value.slice(1)] : panelTabs.value;
});
const cardFacts = computed<DetailFact[]>(() => {
  const v = volunteer.value;
  if (!v) return [];
  const facts: DetailFact[] = [{ label: t("people.columns.code"), value: v.code }];
  if (v.email) facts.push({ label: t("people.facts.email"), value: v.email });
  if (v.phone) facts.push({ label: t("people.facts.phone"), value: v.phone });
  if (v.last_activity_at) facts.push({ label: t("volunteers.lastActivity"), value: fmt.date(v.last_activity_at) });
  return facts;
});

// charityId hydrates async on full page loads — fetch as soon as it's available.
watch(charityId, (id) => { if (id && !volunteer.value) void load(); }, { immediate: true });

async function load() {
  if (!charityId.value) return;
  loadFailed.value = false;
  try {
    const [v, log, roles, teams] = await Promise.all([
      api.get<Volunteer>(`/charities/${charityId.value}/volunteers/${volunteerId}`),
      api.get<VolunteerStatusLogEntry[]>(`/charities/${charityId.value}/volunteers/${volunteerId}/status-log`),
      api.get<VolunteerRole[]>(`/charities/${charityId.value}/volunteer-roles`).catch(() => []),
      api.get<Team[]>(`/charities/${charityId.value}/teams`).catch(() => []),
    ]);
    volunteer.value = v;
    statusLog.value = log;
    allRoles.value = roles;
    allTeams.value = teams;
  } catch (err) {
    if ((err as ApiError).status === 404) {
      toast.error(t("errors.notFound"));
      void router.replace("/volunteers");
      return;
    }
    loadFailed.value = true;
    toast.error(api.resolveError(err));
  } finally {
    loading.value = false;
  }
}

function retry() {
  loading.value = true;
  void load();
}

/** Background refresh after a status change; the page stays as it is. */
async function reloadVolunteer() {
  if (!charityId.value) return;
  try {
    const [v, log] = await Promise.all([
      api.get<Volunteer>(`/charities/${charityId.value}/volunteers/${volunteerId}`),
      api.get<VolunteerStatusLogEntry[]>(`/charities/${charityId.value}/volunteers/${volunteerId}/status-log`),
    ]);
    volunteer.value = v;
    statusLog.value = log;
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

// One fact saved where it is shown (If-Match, with undo).
const fields = useRecordFieldSave<Volunteer>({
  url: () => (volunteer.value && charityId.value ? `/charities/${charityId.value}/volunteers/${volunteerId}` : null),
  record: volunteer,
  charityId: () => charityId.value,
  reload: reloadVolunteer,
});
function onWizardSaved(updated: Volunteer) {
  volunteer.value = updated;
  showEdit.value = false;
}

async function applyTransition(payload: VolunteerTransitionPayload) {
  if (!volunteer.value || !charityId.value) return;
  try {
    volunteer.value = await api.post<Volunteer>(
      `/charities/${charityId.value}/volunteers/${volunteer.value.id}/transition`,
      payload,
    );
    showTransition.value = false;
    toast.success(t("volunteers.transitionApplied"));
    void reloadVolunteer();
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

const statusRefresh = useVolunteerStatusRefresh();
async function refreshStatus() {
  if (!volunteer.value || !charityId.value) return;
  const next = await statusRefresh.refresh(charityId.value, volunteer.value);
  if (!next) return;
  volunteer.value = next;
  void reloadVolunteer();
}

async function softDelete() {
  if (!volunteer.value || !charityId.value) return;
  if (!(await dialog.confirm({ message: t("volunteers.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject: volunteer.value.full_name }))) return;
  try {
    const id = volunteer.value.id;
    await api.delete(`/charities/${charityId.value}/volunteers/${id}`);
    void undo.deleted(t("volunteers.deleted"), "volunteers.Volunteer", id, () => router.push(`/volunteers/${id}`));
    void router.push("/volunteers");
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div>
    <div v-if="loading" class="space-y-6" role="status" :aria-label="t('common.loading')">
      <UiCard class="flex items-center gap-5 p-6">
        <UiSkeleton class="size-20 rounded-2xl" />
        <div class="flex-1 space-y-2"><UiSkeleton class="h-6 w-1/3" /><UiSkeleton class="h-4 w-1/2" /></div>
      </UiCard>
      <UiSkeletonList variant="cards" :rows="3" />
    </div>

    <UiErrorState v-else-if="loadFailed" @retry="retry" />

    <template v-else-if="volunteer">
      <PersonCard
        kind="volunteer"
        :record-id="volunteer.id"
        :charity-id="charityId"
        :title="volunteer.full_name"
        :status="volunteer.status"
        :facts="cardFacts"
        :tabs="cardTabs"
        primary="edit"
      >
        <template #actions>
          <HistoryButton root-model="volunteers.Volunteer" :root-id="volunteer.id" :title="volunteer.full_name" @reverted="reloadVolunteer" />
          <UiButton v-if="canChangeStatus" variant="outline" @click="refreshStatus"><RefreshCw class="size-4" /> {{ t("volunteers.refreshStatus") }}</UiButton>
          <UiButton v-if="canChangeStatus" variant="outline" @click="showTransition = true"><Shuffle class="size-4" /> {{ t("volunteers.changeStatus") }}</UiButton>
          <UiButton v-if="canEdit" key="edit" data-testid="volunteer-edit" @click="showEdit = true"><Pencil class="size-4" /> {{ t("common.edit") }}</UiButton>
          <UiIconButton v-if="canDelete" variant="danger" :label="t('volunteers.deleteVolunteer')" @click="softDelete"><Trash2 class="size-4" /></UiIconButton>
        </template>
        <template v-if="documentsTab.visible.value && charityId" #tab-documents>
          <VolunteerDocumentsTab :charity-id="charityId" :volunteer="volunteer" @updated="volunteer = $event" />
        </template>
        <template v-for="tab in panelTabs" :key="tab.key" #[`tab-${tab.key}`]>
          <VolunteerTabPanels
            v-if="charityId"
            :tab="tab.key"
            :charity-id="charityId"
            :volunteer="volunteer"
            :can-edit="canEdit"
            :can-change-status="canChangeStatus"
            :roles="allRoles"
            :teams="allTeams"
            :status-log="statusLog"
            :save-field="fields.save"
            @updated="volunteer = $event"
            @reload="reloadVolunteer"
            @end-record="showTransition = true"
          />
        </template>
      </PersonCard>
      <LazyVolunteerWizard
        v-if="charityId && editOpened"
        :charity-id="charityId"
        :volunteer="volunteer"
        :open="showEdit"
        @close="showEdit = false"
        @saved="onWizardSaved"
      />

      <VolunteerStatusTransitionModal
        :open="showTransition"
        :volunteer="volunteer"
        :submit="applyTransition"
        @close="showTransition = false"
      />

    </template>
  </div>
</template>
