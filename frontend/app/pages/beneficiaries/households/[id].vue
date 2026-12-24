<script setup lang="ts">
import { onBeforeUnmount } from "vue";
import { ArrowLeft, ClipboardCheck, ClipboardList, History, Home, Pencil, Users } from "lucide-vue-next";
import type { ApiError, BeneficiaryHousehold } from "~/types";
import type { TabItem } from "~/components/ui/Tabs.vue";
import type { DetailFact } from "~/components/DetailShellFacts.vue";
import DetailShell from "~/components/DetailShell.vue";
import HouseholdAssessmentsSection from "~/components/assessments/HouseholdAssessmentsSection.vue";
import HouseholdDeleteButton from "~/components/beneficiaries/HouseholdDeleteButton.vue";
import HouseholdFormModal from "~/components/beneficiaries/HouseholdFormModal.vue";
import HouseholdMembers from "~/components/beneficiaries/HouseholdMembers.vue";
import HouseholdProfileFacts from "~/components/beneficiaries/HouseholdProfileFacts.vue";
import HouseholdTimeline from "~/components/beneficiaries/HouseholdTimeline.vue";
import { useRecordFieldSave } from "~/composables/useRecordFieldSave";
import { keepHiddenHousehold } from "~/utils/beneficiaryForm";
import { BENEFICIARY_FAMILY } from "~/utils/statusFamilies";
import { familyOf } from "~/utils/status";

/**
 * A household's record page: a tab strip that stays in view, facts saved in place with undo, its people, its needs
 * assessments and one timeline. The edit window stays for a whole-form change.
 */
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const route = useRoute();
const router = useRouter();
const modules = useModules();

const householdId = route.params.id as string;
const household = ref<BeneficiaryHousehold | null>(null);
const loading = ref(true);
const loadFailed = ref(false);
const showEdit = ref(false);

const charityId = computed(() => charity.current.value?.id);
const base = computed(() => `/charities/${charityId.value}/households/${householdId}`);
const canEdit = computed(() => charity.hasPermission("beneficiaries.edit"));
const showAssessments = computed(() => modules.hasModule("beneficiaries")
  && ["assessments.view", "assessments.collect", "assessments.manage"].some((code) => charity.hasPermission(code)));

const tabs = computed<TabItem[]>(() => [
  { key: "profile", label: t("people.card.summary"), icon: ClipboardList },
  { key: "members", label: t("beneficiaries.householdRecord.members"), icon: Users, count: household.value?.members?.length || undefined },
  { key: "history", label: t("ui.record.timeline.tab"), icon: History },
  ...(showAssessments.value ? [{ key: "assessments", label: t("assessments.household.title"), icon: ClipboardCheck }] : []),
]);
const status = computed(() => {
  const value = household.value?.status ?? "registered";
  return { family: familyOf(BENEFICIARY_FAMILY, value), label: t(`beneficiaries.st_${value}`) };
});
const facts = computed<DetailFact[]>(() => {
  const h = household.value;
  if (!h) return [];
  const list: DetailFact[] = [{ label: t("beneficiaries.code"), value: h.code }];
  const place = [h.district, h.city].filter(Boolean).join(", ");
  if (place) list.push({ label: t("people.facts.location"), value: place });
  list.push({ label: t("beneficiaries.householdRecord.members"), value: String(h.member_count) });
  // A hidden phone (no view_sensitive) is left out of the strip rather than shown masked.
  if (h.phone && !h.sensitive_hidden) list.push({ label: t("people.facts.phone"), value: h.phone });
  return list;
});

// Tenant: a switch drops the previous charity's household and closes the edit window in the same tick, and every read
// still out is invalidated (`ticket`); an id of another charity is then a 404 shown in place.
let ticket = 0;
let switchedRead = false;
onBeforeUnmount(() => ticket++);
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  ticket++;
  switchedRead = true;
  household.value = null;
  [showEdit.value, loading.value, loadFailed.value] = [false, true, false];
}, { flush: "sync" });
watch(charityId, (id) => { if (id && !household.value) void load(); }, { immediate: true });

function stillCurrent(asked: number, charityAsked: string | undefined) {
  return asked === ticket && charityAsked === charityId.value;
}

async function load() {
  if (!charityId.value) return;
  const [asked, charityAsked, afterSwitch] = [ticket, charityId.value, switchedRead];
  switchedRead = false;
  loadFailed.value = false;
  try {
    const found = await api.get<BeneficiaryHousehold>(base.value);
    if (stillCurrent(asked, charityAsked)) household.value = found;
  } catch (err) {
    if (!stillCurrent(asked, charityAsked)) return;
    if ((err as ApiError).status === 404 && !afterSwitch) {
      toast.error(t("errors.notFound"));
      void router.replace("/beneficiaries?tab=households");
      return;
    }
    loadFailed.value = true;
    if ((err as ApiError).status !== 404) toast.error(api.resolveError(err));
  } finally {
    if (stillCurrent(asked, charityAsked)) loading.value = false;
  }
}

function retry() {
  loading.value = true;
  void load();
}

async function reload() {
  const [asked, charityAsked] = [ticket, charityId.value];
  if (!charityAsked) return;
  try {
    const found = await api.get<BeneficiaryHousehold>(base.value);
    if (stillCurrent(asked, charityAsked)) household.value = found;
  } catch (err) {
    if (stillCurrent(asked, charityAsked)) toast.error(api.resolveError(err));
  }
}

const fields = useRecordFieldSave<BeneficiaryHousehold>({
  url: () => (household.value && charityId.value ? base.value : null),
  record: household,
  charityId: () => charityId.value,
  reload,
  shown: keepHiddenHousehold,
});

function onEdited(saved: BeneficiaryHousehold) {
  if (household.value) household.value = keepHiddenHousehold(household.value, saved);
  showEdit.value = false;
  toast.success(t("beneficiaries.saved"));
}

function onDeleted() {
  void router.push("/beneficiaries?tab=households");
}
</script>

<template>
  <div>
    <template v-if="household && !loading && !loadFailed && charityId">
      <DetailShell
        :title="household.head_name || household.code"
        :icon="Home"
        back-to="/beneficiaries?tab=households"
        :back-label="t('beneficiaries.tabHouseholds')"
        :status="status"
        :facts="facts"
        :tabs="tabs"
        primary="edit"
        :wide-keep="1"
        id-prefix="household"
        :echo-id="household.id"
        data-testid="household-page"
      >
        <template #actions>
          <UiButton v-if="canEdit" key="edit" data-testid="household-edit" @click="showEdit = true"><Pencil class="size-4" /> {{ t("common.edit") }}</UiButton>
          <HouseholdDeleteButton key="delete" :charity-id="charityId" :household="household" @deleted="onDeleted" />
        </template>
        <template #tab-profile>
          <HouseholdProfileFacts :household="household" :can-edit="canEdit" :save-field="fields.save" />
        </template>
        <template #tab-members>
          <HouseholdMembers :members="household.members ?? []" />
        </template>
        <template #tab-history>
          <HouseholdTimeline :household="household" @changed="reload" />
        </template>
        <template #tab-assessments>
          <HouseholdAssessmentsSection :household-id="household.id" />
        </template>
      </DetailShell>
      <HouseholdFormModal :key="`edit-${charityId}`" :open="showEdit" :charity-id="charityId" :household="household" @close="showEdit = false" @saved="onEdited" @deleted="onDeleted" />
    </template>
    <template v-else>
      <UiButton variant="ghost" size="sm" class="mb-4 hidden lg:inline-flex" data-testid="back" @click="router.push('/beneficiaries?tab=households')">
        <ArrowLeft class="size-4" /> {{ t("common.back") }}
      </UiButton>
      <div v-if="loading" class="space-y-6" role="status" :aria-label="t('common.loading')">
        <UiSkeleton class="h-8 w-1/3" />
        <UiSkeletonList variant="cards" :rows="3" />
      </div>
      <UiErrorState v-else-if="loadFailed" @retry="retry" />
    </template>
  </div>
</template>
