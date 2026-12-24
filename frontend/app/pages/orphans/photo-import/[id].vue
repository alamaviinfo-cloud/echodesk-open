<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Lock, SearchX } from "lucide-vue-next";
import { usePhotoImportReview } from "~/composables/usePhotoImportReview";
import { useCharityReload } from "~/composables/useCharityReload";
import { DRAFT_STATUS_FAMILY, PHOTO_IMPORT_ICON, PHOTO_IMPORT_PATH } from "~/utils/photoImport";
import PhotoImportDraftState from "~/components/photoImport/PhotoImportDraftState.vue";
import PhotoImportResult from "~/components/photoImport/PhotoImportResult.vue";
import PhotoImportReviewGrid from "~/components/photoImport/PhotoImportReviewGrid.vue";
import PhotoImportReviewActions from "~/components/photoImport/PhotoImportReviewActions.vue";
import OrphanStepUpModal from "~/components/orphans/OrphanStepUpModal.vue";

// Photo import: one draft beside its photographed pages. Nothing is saved until the person approves;
// approval runs the importer's own checks and batch (undo from the importer's history). Only the uploader opens it.
// In the glass design: the review bar sticks to the foot and asks the approval in
// place, the page photo folds above the fields on a phone, a confirmed value folds to one line.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const route = useRoute();
const charity = useCharity();
const charityId = computed(() => charity.current.value?.id ?? "");
const draftId = computed(() => String(route.params.id ?? ""));
const review = usePhotoImportReview(draftId);
const { draft, dirty, error, locked, notFound, approved, pending } = review;
const duplicateMode = ref<"skip" | "create">("skip");
useUnsavedGuard(dirty);

const title = computed(() => (draft.value ? t(`photoImport.review.title.${draft.value.mode}`) : t("photoImport.title")));
usePageTitle(title);
const ready = computed(() => draft.value?.status === "ready");

// Tenant (the glass design on or off): another charity or another draft drops this draft (values, page links, selection, duplicate
// choice, a step-up still asked) in the same tick and voids what is still out; the new one is read afterwards, after
// the new permissions are set. Another charity's draft id is the "not found" state.
function forget() {
  review.reset();
  duplicateMode.value = "skip";
}
useCharityReload({ charityId: () => charityId.value, clear: forget, reload: () => void review.load() });
watch(draftId, (id, before) => {
  if (before) forget();
  if (id && charityId.value) void review.load();
}, { immediate: true, flush: "sync" });
watch(charityId, (id, before) => {
  if (id && !before) void review.load();
});

const description = computed(() => {
  const d = draft.value;
  if (!d) return "";
  if (d.mode === "form" && d.round) return t("photoImport.review.inRound", { round: `${d.round.code_prefix} · ${d.round.name}` });
  if (d.mode === "document" && d.orphan) return t("photoImport.review.forFile", { file: d.orphan.file_number, type: d.doc_type ? t(`orphans.docTypes.${d.doc_type}`) : "" });
  return t("photoImport.review.pages", { n: d.page_count });
});
</script>

<template>
  <div>
    <PageHeader :title="title" :description="description" :icon="PHOTO_IMPORT_ICON" :back-to="PHOTO_IMPORT_PATH" :back-label="t('photoImport.title')" />

    <EmptyState v-if="notFound" :icon="SearchX" :title="t('photoImport.review.notFound')" data-testid="photo-import-not-found" />
    <UiErrorState v-else-if="error && !draft" :message="error" @retry="review.load()" />
    <EmptyState v-else-if="locked" :icon="Lock" :title="t('photoImport.review.locked')" data-testid="photo-import-locked">
      <template #actions>
        <UiButton variant="outline" data-testid="photo-import-unlock" @click="review.load()">{{ t("photoImport.review.unlock") }}</UiButton>
      </template>
    </EmptyState>
    <UiSkeletonList v-else-if="!draft" :rows="4" />
    <div v-else class="space-y-v2-16">
      <div class="flex flex-wrap items-center gap-v2-8 text-v2-body-sm text-v2-muted">
        <UiStatusBadge :family="DRAFT_STATUS_FAMILY[draft.status]" :label="t(`photoImport.statuses.${draft.status}`)" data-testid="photo-import-status" />
        <span v-if="ready">{{ t("photoImport.review.unsureLeft", { n: pending }) }}</span>
      </div>

      <PhotoImportDraftState :draft="draft" />
      <PhotoImportResult v-if="approved || draft.result" :result="(approved ?? draft.result)!" />
      <PhotoImportReviewGrid v-if="ready" v-model:duplicate-mode="duplicateMode" :draft="draft" :review="review" />
      <PhotoImportReviewActions v-if="draft.status !== 'approved'" :draft="draft" :review="review" :duplicate-mode="duplicateMode" />
    </div>

    <OrphanStepUpModal :open="review.stepUp.open.value" @verified="review.stepUp.verified" @close="review.stepUp.cancel" />
  </div>
</template>
