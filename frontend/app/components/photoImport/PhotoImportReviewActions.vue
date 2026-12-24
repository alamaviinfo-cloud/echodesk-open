<script setup lang="ts">
import type { PhotoImportDraft } from "~/types/photoImport";
import type { usePhotoImportReview } from "~/composables/usePhotoImportReview";
import { PHOTO_IMPORT_PATH } from "~/utils/photoImport";
import PhotoImportCamReviewBar from "~/components/photoImport/cam/PhotoImportCamReviewBar.vue";

/**
 * A draft's actions with their questions and answers: save, approve (the bar asks what will be written in place), reject and delete (their confirms name the
 * draft's kind, never a value read from the photo), retry. An approved import offers no "Undo" here: its undo is the
 * importer's own history.
 */
const props = defineProps<{ draft: PhotoImportDraft; review: ReturnType<typeof usePhotoImportReview>; duplicateMode: "skip" | "create" }>();
const { t } = useI18n();
const router = useRouter();
const toast = useToast();
const dialog = useConfirm();
const { groups, dirty, busy, actionError, pending, block } = props.review;

function confirmText(): string {
  const d = props.draft;
  if (d.mode === "list") {
    const rule = d.status_rule?.keeps_status ? t("photoImport.review.confirm.keepsStatus") : t("photoImport.review.confirm.candidates");
    return `${t("photoImport.review.confirm.list", { n: groups.value.length })} ${rule}`;
  }
  if (d.mode === "form") return t("photoImport.review.confirm.form", { n: groups.value.filter((g) => g.kind === "member").length });
  return t("photoImport.review.confirm.document");
}
const subject = () => t(`photoImport.modes.${props.draft.mode}`);
const failed = () => actionError.value && toast.error(actionError.value);

async function approve() {
  if (await props.review.approve(props.duplicateMode)) toast.success(t("photoImport.review.approved"));
  else if (actionError.value) toast.error(actionError.value);
  else if (block.value === "errors") toast.error(t("photoImport.review.block.errors"));
}

async function reject() {
  if (!(await dialog.confirm({ message: t("photoImport.review.rejectConfirm"), confirmText: t("photoImport.review.reject"), subject: subject(), verb: t("photoImport.review.reject") }))) return;
  if (await props.review.reject()) toast.success(t("photoImport.review.rejectedToast"));
  else failed();
}

async function remove() {
  if (!(await dialog.confirm({ message: t("photoImport.review.deleteConfirm"), confirmText: t("photoImport.review.delete"), danger: true, subject: subject(), verb: t("photoImport.review.delete") }))) return;
  if (await props.review.remove()) {
    toast.success(t("photoImport.review.deleted"));
    void router.push(PHOTO_IMPORT_PATH);
  } else failed();
}

async function retry() {
  if (await props.review.retry()) toast.success(t("photoImport.review.retried"));
  else failed();
}

async function save() {
  if (await props.review.save()) toast.success(t("photoImport.review.saved"));
  else failed();
}
</script>

<template>
  <PhotoImportCamReviewBar
    :status="draft.status"
    :dirty="dirty"
    :block="block"
    :pending="pending"
    :busy="busy"
    :message="draft.status === 'ready' ? confirmText() : ''"
    @save="save"
    @approve="approve"
    @reject="reject"
    @remove="remove"
    @retry="retry"
  />
</template>
