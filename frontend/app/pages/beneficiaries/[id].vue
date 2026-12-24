<script setup lang="ts">
import { onBeforeUnmount } from "vue";
import {
  Archive, ArchiveRestore, ArrowLeft, ClipboardCheck, ClipboardList, History, ListChecks, MessageSquare, Package, Pencil, Shuffle, Trash2,
} from "lucide-vue-next";
import type { ApiError, Beneficiary, BeneficiaryStatus, BeneficiaryStatusLog, Distribution } from "~/types";
import type { TabItem } from "~/components/ui/Tabs.vue";
import type { DetailFact } from "~/components/DetailShellFacts.vue";
import BeneficiaryTabPanels from "~/components/beneficiaries/BeneficiaryTabPanels.vue";
import PersonCard from "~/components/people/PersonCard.vue";
import type { BeneficiaryTransitionPayload } from "~/components/beneficiaries/BeneficiaryStatusTransitionModal.vue";
import { isClient } from "~/utils/env";
import { useRecordFieldSave } from "~/composables/useRecordFieldSave";
import { keepHiddenBeneficiary } from "~/utils/beneficiaryForm";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const route = useRoute();
const router = useRouter();

const beneficiaryId = route.params.id as string;
const beneficiary = ref<Beneficiary | null>(null);
const statusLog = ref<BeneficiaryStatusLog[]>([]);
const distributions = ref<Distribution[]>([]);
// Only the first load replaces the page with a skeleton; later refreshes keep it on screen.
const loading = ref(true);
const loadFailed = ref(false);
const showEdit = ref(false);
const showTransition = ref(false);

const charityId = computed(() => charity.current.value?.id);
usePageTitle(computed(() => beneficiary.value?.full_name || t("nav.beneficiaries")));

const canEdit = computed(() => charity.hasPermission("beneficiaries.edit"));
const canDelete = computed(() => charity.hasPermission("beneficiaries.delete"));
const canChangeStatus = computed(
  () => charity.hasPermission("beneficiaries.change_status") || charity.hasPermission("beneficiaries.edit"),
);

const isArchived = computed(() => beneficiary.value?.status === "archived");

// Survey responses linked to the person, for people who may see survey results.
const modules = useModules();
const showSurveys = computed(() => modules.hasModule("surveys") && charity.hasPermission("surveys.view"));
// The household's needs assessments, for people who may read assessments.
const showAssessments = computed(() => !!beneficiary.value?.household_id && modules.hasModule("beneficiaries")
  && ["assessments.view", "assessments.collect", "assessments.manage"].some((code) => charity.hasPermission(code)));
const tabs = computed<TabItem[]>(() => [
  { key: "profile", label: t("beneficiaries.tabProfile"), icon: ClipboardList },
  { key: "distributions", label: t("beneficiaries.distributions"), icon: Package, count: distributions.value.length || undefined },
  { key: "feedback", label: t("beneficiaries.feedback"), icon: MessageSquare },
  { key: "history", label: t("ui.record.timeline.tab"), icon: History },
  ...(showSurveys.value ? [{ key: "surveys", label: t("surveys.record.tab"), icon: ListChecks }] : []),
  ...(showAssessments.value ? [{ key: "assessments", label: t("assessments.household.title"), icon: ClipboardCheck }] : []),
]);

const base = computed(() => `/charities/${charityId.value}/beneficiaries/${beneficiaryId}`);

// The person card (components/people/PersonCard) with the summary first.
const cardTabs = computed<TabItem[]>(() => tabs.value.map((tab) => (tab.key === "profile" ? { ...tab, label: t("people.card.summary") } : tab)));
const cardFacts = computed<DetailFact[]>(() => {
  const b = beneficiary.value;
  if (!b) return [];
  const facts: DetailFact[] = [{ label: t("people.columns.code"), value: b.code }];
  // A hidden phone (no view_sensitive) is left out of the strip rather than shown masked.
  if (b.phone && !b.sensitive_hidden) facts.push({ label: t("people.facts.phone"), value: b.phone });
  if (b.community) facts.push({ label: t("beneficiaries.community"), value: b.community });
  // The person's household opens its own record page.
  if (b.household_id) {
    const value = b.is_head ? t("people.facts.householdHead") : t("beneficiaries.householdRecord.open");
    facts.push({ label: t("people.facts.household"), value, to: `/beneficiaries/households/${b.household_id}` });
  } else if (b.is_head) facts.push({ label: t("people.facts.household"), value: t("people.facts.householdHead") });
  return facts;
});

// Tenant: a switch drops the previous charity's record, history and distributions and closes the edit
// and status forms in the same tick, and invalidates every read still out (`ticket`); the new charity's read runs in
// the normal flush (`useCharity` sets the permissions after `current`), where an id of another charity is a 404 shown
// in place (`switchedRead`). Before, the old record stayed on screen and its buttons wrote to the new charity's address.
let ticket = 0;
// A read a switch started never navigates (the switch may be a `?charity=` link leaving this page): its 404 stays here.
let switchedRead = false;
onBeforeUnmount(() => ticket++);
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  ticket++;
  switchedRead = true;
  [beneficiary.value, statusLog.value, distributions.value] = [null, [], []];
  [showEdit.value, showTransition.value, loading.value, loadFailed.value] = [false, false, true, false];
}, { flush: "sync" });
// charityId hydrates async on full page loads — fetch as soon as it's available.
watch(charityId, (id) => { if (id && !beneficiary.value) void load(); }, { immediate: true });

/** True while the page still shows the charity (and read) an answer was asked for. */
function stillCurrent(asked: number, charityAsked: string | undefined) {
  return asked === ticket && charityAsked === charityId.value;
}

async function load() {
  if (!charityId.value) return;
  const [asked, charityAsked, afterSwitch] = [ticket, charityId.value, switchedRead];
  switchedRead = false;
  loadFailed.value = false;
  try {
    const [found, log, dists] = await Promise.all([
      api.get<Beneficiary>(base.value),
      api.get<BeneficiaryStatusLog[]>(`${base.value}/status-log`).catch(() => [] as BeneficiaryStatusLog[]),
      // Backend caps the distributions page size at 300.
      api
        .get<{ count: number; results: Distribution[] }>(
          `/charities/${charityId.value}/distributions?beneficiary_id=${beneficiaryId}&limit=300`,
        )
        .catch(() => ({ count: 0, results: [] as Distribution[] })),
    ]);
    if (!stillCurrent(asked, charityAsked)) return;
    beneficiary.value = found;
    statusLog.value = log;
    distributions.value = dists.results;
  } catch (err) {
    if (!stillCurrent(asked, charityAsked)) return;
    if ((err as ApiError).status === 404 && afterSwitch) {
      loadFailed.value = true;
      return;
    }
    if ((err as ApiError).status === 404) {
      toast.error(t("errors.notFound"));
      void router.replace("/beneficiaries");
      return;
    }
    loadFailed.value = true;
    toast.error(api.resolveError(err));
  } finally {
    if (stillCurrent(asked, charityAsked)) loading.value = false;
  }
}

function retry() {
  loading.value = true;
  void load();
}

/** Background refresh of the record and its history; the page stays as it is. */
async function reloadRecord() {
  const [asked, charityAsked] = [ticket, charityId.value];
  if (!charityAsked) return;
  try {
    const [found, log] = await Promise.all([
      api.get<Beneficiary>(base.value),
      api.get<BeneficiaryStatusLog[]>(`${base.value}/status-log`),
    ]);
    if (!stillCurrent(asked, charityAsked)) return;
    beneficiary.value = found;
    statusLog.value = log;
  } catch (err) {
    if (stillCurrent(asked, charityAsked)) toast.error(api.resolveError(err));
  }
}

async function reloadDistributions() {
  const [asked, charityAsked] = [ticket, charityId.value];
  if (!charityAsked) return;
  try {
    const res = await api.get<{ count: number; results: Distribution[] }>(
      `/charities/${charityAsked}/distributions?beneficiary_id=${beneficiaryId}&limit=300`,
    );
    if (stillCurrent(asked, charityAsked)) distributions.value = res.results;
  } catch (err) {
    if (stillCurrent(asked, charityAsked)) toast.error(api.resolveError(err));
  }
}

function goBack() {
  // Going back keeps the list's filters and scroll position (they live in the URL).
  if (isClient && window.history.state?.back) router.back();
  else void router.push("/beneficiaries");
}

// A fact of the summary tab saved where it is shown, with undo.
const fields = useRecordFieldSave<Beneficiary>({
  url: () => (beneficiary.value && charityId.value ? base.value : null),
  record: beneficiary,
  charityId: () => charityId.value,
  reload: reloadRecord,
  shown: keepHiddenBeneficiary,
});
function onEdited(updated: Beneficiary) {
  const before = beneficiary.value;
  beneficiary.value = before ? keepHiddenBeneficiary(before, updated) : updated;
  showEdit.value = false;
}

/** `url` is the record's transition address in the charity the step was started in (an undo carries its own). */
async function postTransition(payload: BeneficiaryTransitionPayload, url = `${base.value}/transition`): Promise<boolean> {
  const [asked, charityAsked] = [ticket, charityId.value];
  if (!charityAsked) return false;
  try {
    const updated = await api.post<Beneficiary>(url, payload);
    if (!stillCurrent(asked, charityAsked)) return false;
    beneficiary.value = updated;
    void reloadRecord();
    return true;
  } catch (err) {
    if (stillCurrent(asked, charityAsked)) toast.error(api.resolveError(err));
    return false;
  }
}

async function applyTransition(payload: BeneficiaryTransitionPayload) {
  const previous = beneficiary.value?.status;
  if (!previous || !(await postTransition(payload))) return;
  showTransition.value = false;
  if (payload.to_status === "archived") announceArchived(previous);
  else toast.success(t("beneficiaries.statusChanged"));
}

/** Archiving is reversible (archived → any active status), so it offers an undo. */
let archivedToast: number | null = null;
function announceArchived(previous: BeneficiaryStatus) {
  // The undo belongs to this record in this charity: after a switch it does nothing (never the new charity's address).
  const [url, charityAsked] = [`${base.value}/transition`, charityId.value];
  archivedToast = toast.success(t("beneficiaries.archivedToast"), {
    action: {
      label: t("common.undo"),
      handler: async () => {
        if (charityAsked !== charityId.value) return;
        if (await postTransition({ to_status: previous, note: t("beneficiaries.archiveUndoneNote") }, url)) {
          toast.success(t("beneficiaries.restoredToast"));
        }
      },
    },
  });
}

async function quickArchive() {
  if (!beneficiary.value) return;
  const reason = await dialog.prompt({
    title: t("beneficiaries.archiveTitle"),
    message: t("beneficiaries.archivePromptMessage", { name: beneficiary.value.full_name }),
    inputLabel: t("beneficiaries.archiveReason"),
    placeholder: t("beneficiaries.archiveReasonPlaceholder"),
    confirmText: t("beneficiaries.archive"),
    required: true,
    subject: beneficiary.value.full_name,
  });
  if (reason === null || !reason.trim()) return;
  await applyTransition({ to_status: "archived", note: reason.trim() });
}

async function quickRestore() {
  if (!(await postTransition({ to_status: "registered", note: "" }))) return;
  // The archive's undo is spent once the record is back.
  if (archivedToast !== null) toast.remove(archivedToast);
  archivedToast = null;
  toast.success(t("beneficiaries.restoredToast"));
}

async function remove() {
  if (!beneficiary.value || !charityId.value) return;
  const [url, asked, charityAsked] = [base.value, ticket, charityId.value];
  const subject = beneficiary.value.full_name;
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject }))) return;
  if (!stillCurrent(asked, charityAsked)) return;
  try {
    await api.delete(url);
    if (!stillCurrent(asked, charityAsked)) return;
    toast.success(t("beneficiaries.deleted"));
    void router.push("/beneficiaries");
  } catch (err) {
    if (stillCurrent(asked, charityAsked)) toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div>
    <template v-if="beneficiary && !loading && !loadFailed && charityId">
      <PersonCard
        kind="beneficiary"
        :record-id="beneficiary.id"
        :charity-id="charityId"
        :title="beneficiary.full_name"
        :status="beneficiary.status"
        :facts="cardFacts"
        :tabs="cardTabs"
        primary="edit"
        :wide-keep="1"
      >
        <!-- Editing is the one filled action; the rest wait in "⋯". Archiving has one way in (here, with its reason);
             the change history opens from the history tab. -->
        <template #actions>
          <UiButton v-if="canEdit" key="edit" data-testid="beneficiary-edit" @click="showEdit = true"><Pencil class="size-4" /> {{ t("common.edit") }}</UiButton>
          <UiButton v-if="canChangeStatus" key="status" variant="outline" data-testid="beneficiary-status" @click="showTransition = true"><Shuffle class="size-4" /> {{ t("beneficiaries.changeStatus") }}</UiButton>
          <UiButton v-if="canChangeStatus && !isArchived" key="archive" variant="outline" data-testid="quick-archive" @click="quickArchive"><Archive class="size-4" /> {{ t("beneficiaries.archive") }}</UiButton>
          <UiButton v-if="canChangeStatus && isArchived" key="restore" variant="outline" data-testid="quick-restore" @click="quickRestore"><ArchiveRestore class="size-4" /> {{ t("beneficiaries.restore") }}</UiButton>
          <UiButton v-if="canDelete" key="delete" variant="outline" data-testid="beneficiary-delete" @click="remove"><Trash2 class="size-4" /> {{ t("beneficiaries.deleteBeneficiary") }}</UiButton>
        </template>
        <template v-for="tab in cardTabs" :key="tab.key" #[`tab-${tab.key}`]>
          <BeneficiaryTabPanels
            :tab="tab.key"
            :charity-id="charityId"
            :beneficiary="beneficiary"
            :distributions="distributions"
            :status-log="statusLog"
            :can-edit="canEdit"
            :save-field="fields.save"
            @changed="reloadRecord"
            @distributions-changed="reloadDistributions"
          />
        </template>
      </PersonCard>
      <BeneficiaryFormModal :key="`edit-${charityId}`" :open="showEdit" :charity-id="charityId" :beneficiary="beneficiary" @close="showEdit = false" @saved="onEdited" />
      <BeneficiaryStatusTransitionModal :open="showTransition" :beneficiary="beneficiary" :submit="applyTransition" @close="showTransition = false" />
    </template>
    <template v-else>
    <UiButton variant="ghost" size="sm" class="mb-4 hidden lg:inline-flex" data-testid="back" @click="goBack">
      <ArrowLeft class="size-4" /> {{ t("common.back") }}
    </UiButton>

    <div v-if="loading" class="space-y-6" role="status" :aria-label="t('common.loading')">
      <UiCard class="flex items-center gap-5 p-6">
        <UiSkeleton class="size-20 rounded-2xl" />
        <div class="flex-1 space-y-2"><UiSkeleton class="h-6 w-1/3" /><UiSkeleton class="h-4 w-1/2" /></div>
      </UiCard>
      <UiSkeletonList variant="cards" :rows="3" />
    </div>

    <UiErrorState v-else-if="loadFailed" @retry="retry" />

    </template>
  </div>
</template>
