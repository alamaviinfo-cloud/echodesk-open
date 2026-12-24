<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ClipboardCheck, CopyPlus, Lock, Trash2, TriangleAlert } from "lucide-vue-next";
import type { AssessmentDetail } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { canMakeNewVersion, householdLabel } from "~/utils/assessments/form";
import AssessmentRecordSections from "~/components/assessments/AssessmentRecordSections.vue";

// One version of a household's assessment: every section read-only (hidden levels say "hidden"), the roster and its
// open decisions, the versions, "New version" (from the newest only) and deleting a version (managers). A version that
// made a new household while a similar one existed names the possible duplicates (no merge yet).
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const route = useRoute();
const toast = useToast();
const dialog = useConfirm();
const charity = useCharity();
const fmt = useFormat();
const assessments = useAssessmentsApi();
const id = computed(() => String(route.params.id));
const detail = ref<AssessmentDetail | null>(null);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const canCollect = computed(() => charity.hasPermission("assessments.collect") || charity.hasPermission("assessments.manage"));
const canManage = computed(() => charity.hasPermission("assessments.manage"));
const mayVersion = computed(() => !!detail.value && canMakeNewVersion(detail.value));
// The households list opens a household found by its code; without `beneficiaries.view` only the codes show.
const opensHouseholds = computed(() => charity.hasPermission("beneficiaries.view"));
const title = computed(() => (detail.value ? `${detail.value.code} · v${detail.value.version}` : t("assessments.title")));
usePageTitle(title);

// Tenant: a switch drops the version in the same tick and voids
// every read still out (`switches`, also on unmount); the id is read again in the new charity in the normal flush, where
// another charity's id is the error state in place (never a navigation: the switch may be a `?charity=` link leaving).
let switches = 0;
let reads = 0;
onBeforeUnmount(() => switches++);
watch(() => charity.current.value?.id, (now, before) => {
  if (!before || now === before) return;
  switches++;
  [detail.value, state.value] = [null, "loading"];
}, { flush: "sync" });

async function load(quiet = false) {
  const [asked, switchedAt] = [++reads, switches];
  if (!quiet) state.value = "loading";
  try {
    const found = await assessments.get(id.value);
    if (asked !== reads || switchedAt !== switches) return;
    detail.value = found;
    state.value = "ready";
  } catch (err) {
    if (asked !== reads || switchedAt !== switches) return;
    error.value = assessments.resolveError(err);
    if (!quiet || state.value !== "ready") state.value = "error";
    else toast.error(error.value);
  }
}
watch([id, () => charity.current.value?.id], () => void load(), { immediate: true });

/** A fresh per-viewer link for the signature (they expire). */
async function signatureLink(): Promise<string | null> {
  try {
    return (await assessments.get(id.value)).consent_signature_url || null;
  } catch {
    return null;
  }
}

/** Deletes the version shown, only in the charity it was shown in (its late answer is dropped after a switch). */
async function remove() {
  const version = detail.value;
  if (!version) return;
  const switchedAt = switches;
  const ok = await dialog.confirm({
    title: t("assessments.detail.deleteTitle"),
    message: t(version.is_latest && (version.versions?.length ?? 0) > 1 ? "assessments.detail.deleteLatest" : "assessments.detail.deleteText"),
    danger: true,
    confirmText: t("common.delete"),
    subject: `${version.code} v${version.version}`,
  });
  if (!ok || switchedAt !== switches) return;
  try {
    await assessments.remove(version.id);
    if (switchedAt !== switches) return;
    toast.success(t("assessments.detail.deleted"));
    const next = version.versions?.find((v) => v.id !== version.id);
    await navigateTo(next ? `/assessments/${next.id}` : "/assessments", { replace: true });
  } catch (err) {
    if (switchedAt === switches) toast.error(assessments.resolveError(err));
  }
}
</script>

<template>
  <div class="mx-auto w-full max-w-6xl">
    <UiSkeletonList v-if="state === 'loading'" :rows="6" />
    <template v-else-if="state === 'error'">
      <PageHeader :title="t('assessments.title')" :icon="ClipboardCheck" back-to="/assessments" />
      <UiErrorState :message="error" @retry="load()" />
    </template>
    <template v-else-if="detail">
      <PageHeader :title="title" :description="[householdLabel(detail.household), detail.round.name].filter(Boolean).join(' · ')" :icon="ClipboardCheck" back-to="/assessments">
        <template #actions>
          <UiActionBar primary="version">
            <UiButton v-if="canManage" key="delete" variant="outline" data-testid="assessment-delete" @click="remove"><Trash2 class="size-4" aria-hidden="true" /> {{ t("assessments.detail.delete") }}</UiButton>
            <UiButton v-if="canCollect && detail.is_latest && mayVersion" key="version" data-testid="assessment-new-version" @click="navigateTo({ path: '/assessments/new', query: { based_on: detail.id } })">
              <CopyPlus class="size-4" aria-hidden="true" /> {{ t("assessments.detail.newVersion") }}
            </UiButton>
          </UiActionBar>
        </template>
      </PageHeader>

      <div class="space-y-v2-12">
        <p class="flex flex-wrap gap-x-v2-16 gap-y-v2-4 text-sm text-v2-muted">
          <span>{{ t(`assessments.choices.source.${detail.source}`) }}</span>
          <span>{{ t("assessments.detail.savedAt", { at: fmt.dateTime(detail.created_at) }) }}</span>
          <span v-if="detail.legacy_code">{{ t("assessments.detail.legacyCode", { code: detail.legacy_code }) }}</span>
          <UiStatusBadge v-if="!detail.is_latest" family="closed" :label="t('assessments.detail.older')" />
        </p>
        <div v-if="detail.possible_duplicates?.length" class="space-y-v2-4 rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-sm" role="status" data-testid="assessment-possible-duplicates">
          <p class="flex items-start gap-v2-8">
            <TriangleAlert class="mt-0.5 size-4 shrink-0 text-v2-problem" aria-hidden="true" />
            <span>
              {{ t("assessments.detail.possibleDuplicates") }}
              <template v-for="(other, index) in detail.possible_duplicates" :key="other.id">
                <span v-if="index">, </span>
                <NuxtLink v-if="opensHouseholds" :to="{ path: '/beneficiaries', query: { tab: 'households', q: other.code } }" class="font-medium underline underline-offset-2" dir="ltr">{{ other.code }}</NuxtLink>
                <span v-else class="font-medium" dir="ltr">{{ other.code }}</span>
              </template>
            </span>
          </p>
          <p class="text-v2-muted">{{ t("assessments.detail.possibleDuplicatesHint") }}</p>
        </div>
        <p v-if="detail.hidden.length && canCollect" class="flex items-start gap-v2-8 rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-sm" data-testid="assessment-version-blocked">
          <Lock class="mt-0.5 size-4 shrink-0 text-v2-muted" aria-hidden="true" /> {{ t("assessments.detail.versionBlocked") }}
        </p>
      </div>

      <AssessmentRecordSections :detail="detail" :signature-link="signatureLink" @changed="load(true)" />
    </template>
  </div>
</template>
