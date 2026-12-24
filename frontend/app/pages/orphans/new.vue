<script setup lang="ts">
import { camAnnounce } from "~/composables/useCamEcho";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { Baby } from "lucide-vue-next";
import type { DuplicateCandidate, OrphanSettings } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { childReady, createPayload, duplicateQuery, emptyDraft, householdReady, type NewOrphanDraft } from "~/utils/orphanCreate";
import { isPossibleDuplicate } from "~/utils/orphans";
import OrphanNewHousehold from "~/components/orphans/OrphanNewHousehold.vue";
import OrphanNewChild from "~/components/orphans/OrphanNewChild.vue";
import OrphanNewFile from "~/components/orphans/OrphanNewFile.vue";

// A new orphan file in three steps: the household, the child, the file. The duplicate guard is asked before the
// file step and again when the save answers 409 `possible_duplicate` (also for a new household: the same person's
// entry of the last minutes); the person decides. The draft lives in this page's memory only. Every save sends the
// draft's `client_uuid`, so a re-send after a lost answer gets the first file back (200, same body as the 201).
// Tenant (the glass design on or off): the draft belongs to the charity it was started in. A switch
// empties it (its household and child are the other charity's) and says so; duplicate checks and the settings read
// still out are dropped; a save that answers after the switch says where it was made and opens nothing.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const route = useRoute();
const router = useRouter();
const charity = useCharity();
const orphans = useOrphans();
usePageTitle(computed(() => t("orphans.new.title")));

const canCreate = computed(() => charity.hasPermission("orphans.program") && charity.hasPermission("orphans.edit"));
const canSearch = computed(() => charity.hasPermission("beneficiaries.view"));
const draft = ref<NewOrphanDraft>(emptyDraft(canSearch.value));
const candidates = ref<DuplicateCandidate[]>([]);
const settings = ref<OrphanSettings | null>(null);
const stepError = ref("");
const childTried = ref(false);
const saving = ref(false);
const steps = computed(() => [
  { key: "household", label: t("orphans.new.householdStep") },
  { key: "child", label: t("orphans.new.childStep") },
  { key: "file", label: t("orphans.new.fileStep") },
]);

const charityId = computed(() => charity.current.value?.id ?? "");
let switches = 0;
let emptiedBySwitch = false;
async function loadSettings() {
  const at = switches;
  const answer = canCreate.value ? await orphans.settings().catch(() => null) : null;
  if (at === switches) settings.value = answer;
}

onMounted(() => {
  // A reload loses the draft: start again from the first step.
  if (route.query.step) void router.replace({ query: { ...route.query, step: undefined } });
  void loadSettings();
});

watch(charityId, (id, before) => {
  if (!before || id === before) return;
  switches++;
  emptiedBySwitch = true;
  [candidates.value, settings.value, childTried.value] = [[], null, false];
  draft.value = emptyDraft(false);
  stepError.value = t("orphans.cam.draftSwitched");
}, { flush: "sync" });
// Normal flush: the new charity's permissions are set.
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  draft.value = emptyDraft(canSearch.value);
  void loadSettings();
});
onBeforeUnmount(() => switches++);

async function checkDuplicates(): Promise<boolean> {
  if (draft.value.duplicatesConfirmed) return true;
  const at = switches;
  try {
    const found = await orphans.duplicateCheck(duplicateQuery(draft.value));
    if (at !== switches) return false;
    candidates.value = found;
  } catch (err) {
    if (at === switches) toast.error(api.resolveError(err));
    return false;
  }
  return candidates.value.length === 0;
}

async function validate(key: string): Promise<boolean> {
  stepError.value = "";
  if (key === "household" && !householdReady(draft.value)) stepError.value = t("orphans.new.householdMissing");
  if (key !== "child") return !stepError.value;
  if (childReady(draft.value)) return checkDuplicates();
  // The child step says what is missing at the field (OrphanNewChild `tried`, which also focuses it), not under the
  // buttons: re-armed on every refused Next.
  childTried.value = false;
  await nextTick();
  childTried.value = true;
  return false;
}

function confirmDuplicates() {
  draft.value.duplicatesConfirmed = true;
  candidates.value = [];
}

async function finish() {
  // After a switch the draft was emptied while the rail may still be on the last step: never send it unfilled.
  if (emptiedBySwitch && (!householdReady(draft.value) || !childReady(draft.value))) {
    stepError.value = t(householdReady(draft.value) ? "orphans.new.childMissing" : "orphans.new.householdMissing");
    return;
  }
  const at = switches;
  saving.value = true;
  try {
    // 201 made the file; 200 is this form's earlier save answered again (the file it made): both open the file.
    const created = await orphans.create(createPayload(draft.value));
    if (at !== switches) return void toast.success(t("orphans.cam.savedInOther"));
    toast.success(t("orphans.new.created", { file: created.file_number }));
    camAnnounce(created.id);
    await router.push(`/orphans/${created.id}`);
  } catch (err) {
    if (at !== switches) toast.error(api.resolveError(err));
    else if (isPossibleDuplicate(err)) {
      await checkDuplicates();
      // Never navigate once a switch happened: it may be a `?charity=` link's own navigation.
      if (at === switches) await router.replace({ query: { ...route.query, step: "child" } });
    } else toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div>
    <PageHeader :title="t('orphans.new.title')" :description="t('orphans.new.subtitle')" :icon="Baby" back-to="/orphans" :back-label="t('orphans.title')" />
    <EmptyState v-if="!canCreate" :icon="Baby" :title="t('orphans.new.noPermission')" />
    <UiStepperShell v-else :key="charityId" :steps="steps" :validate="validate" :busy="saving" :finish-label="t('orphans.new.finish')" @finish="finish">
      <template #step-household><OrphanNewHousehold v-model:draft="draft" :can-search="canSearch" /></template>
      <template #step-child><OrphanNewChild v-model:draft="draft" :candidates="candidates" :tried="childTried" @confirm="confirmDuplicates" /></template>
      <template #step-file><OrphanNewFile v-model:draft="draft" :accepted="settings ? settings.accepted_classes : null" /></template>
    </UiStepperShell>
    <p v-if="stepError" class="mt-v2-12 text-v2-body-sm text-v2-problem" role="alert" data-testid="new-step-error">{{ stepError }}</p>
  </div>
</template>
