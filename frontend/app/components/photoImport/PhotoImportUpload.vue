<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Send } from "lucide-vue-next";
import type { PhotoImportDocType, PhotoImportDraftSummary, PhotoImportMode, PhotoImportOrphanRef, PhotoImportStatus } from "~/types/photoImport";
import { usePhotoImport } from "~/composables/usePhotoImport";
import { useOrphanStepUp } from "~/composables/useOrphanStepUp";
import { oversized, uploadGroups, uploadMb } from "~/utils/photoImport";
import PhotoImportModePicker from "~/components/photoImport/PhotoImportModePicker.vue";
import PhotoImportTarget from "~/components/photoImport/PhotoImportTarget.vue";
import PhotoImportFiles from "~/components/photoImport/PhotoImportFiles.vue";
import OrphanStepUpModal from "~/components/orphans/OrphanStepUpModal.vue";

/**
 * A new upload: the mode first, then where it goes, then the pages. Sending only stores the pages and queues the
 * reading (it starts within about a minute); nothing reaches the records before a person approves the draft.
 */
const props = defineProps<{ status: PhotoImportStatus; initialMode?: PhotoImportMode | null }>();
const emit = defineEmits<{ uploaded: [drafts: PhotoImportDraftSummary[]] }>();
const { t } = useI18n();
const toast = useToast();
const client = usePhotoImport();
const stepUp = useOrphanStepUp();

const firstAllowed = (wanted?: PhotoImportMode | null) => (wanted && props.status.modes[wanted] ? wanted : null);
const mode = ref<PhotoImportMode | null>(firstAllowed(props.initialMode));
const roundId = ref("");
const orphan = ref<(PhotoImportOrphanRef & { name: string }) | null>(null);
const docType = ref<PhotoImportDocType | "">("");
const files = ref<File[]>([]);
const draftOf = ref<number[]>([]);
const busy = ref(false);
const progress = ref(0);
const error = ref("");

watch(mode, () => {
  error.value = "";
  if (mode.value === "document") draftOf.value = files.value.map(() => 1);
});

const limits = computed(() => props.status.limits);
const tooHeavy = computed(() => uploadMb(files.value) > limits.value.max_upload_mb);
const targetChosen = computed(() =>
  mode.value === "list" || (mode.value === "form" && !!roundId.value) || (mode.value === "document" && !!orphan.value && !!docType.value));
const canSend = computed(() =>
  !!mode.value && targetChosen.value && files.value.length > 0 && files.value.length <= limits.value.pages_per_upload
  && !oversized(files.value, limits.value.max_file_mb).length && !tooHeavy.value && !busy.value);

function describe(err: unknown): string {
  const code = (err as { detail?: unknown } | null)?.detail;
  if (code === "error.uploads.file_too_large") return t("photoImport.upload.tooLarge", { n: limits.value.max_file_mb });
  if (code === "error.photo_import.upload_too_large") return t("photoImport.upload.tooHeavy", { n: limits.value.max_upload_mb });
  return client.resolveError(err);
}

async function send() {
  if (!canSend.value || !mode.value) return;
  busy.value = true;
  progress.value = 0;
  error.value = "";
  const input = {
    mode: mode.value,
    files: files.value,
    // Only a form is split by the person: a list draft is always one page on the server, a document one draft.
    groups: mode.value === "form" ? uploadGroups(draftOf.value) : undefined,
    round_id: mode.value === "form" ? roundId.value : undefined,
    orphan_id: mode.value === "document" ? orphan.value?.id : undefined,
    doc_type: mode.value === "document" && docType.value ? docType.value : undefined,
  };
  try {
    const answer = await stepUp.run(() => client.upload(input, (fraction) => (progress.value = fraction)));
    if (!answer) return;
    files.value = [];
    draftOf.value = [];
    toast.success(t("photoImport.upload.sent", { n: answer.drafts.length }));
    emit("uploaded", answer.drafts);
  } catch (err) {
    error.value = describe(err);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div class="space-y-v2-16" data-testid="photo-import-upload">
    <PhotoImportModePicker v-model="mode" :allowed="status.modes" :disabled="busy" />
    <template v-if="mode">
      <PhotoImportTarget v-model:round-id="roundId" v-model:orphan="orphan" v-model:doc-type="docType" :mode="mode" :disabled="busy" />
      <PhotoImportFiles
        v-model:files="files"
        v-model:draft-of="draftOf"
        :split="mode === 'form'"
        :max-pages="limits.pages_per_upload"
        :max-mb="limits.max_file_mb"
        :disabled="busy"
      />
      <p v-if="tooHeavy" class="text-v2-body-sm text-v2-problem" role="alert" data-testid="photo-import-too-heavy">{{ t("photoImport.upload.tooHeavy", { n: limits.max_upload_mb }) }}</p>
      <p class="text-v2-caption text-v2-muted">{{ t("photoImport.upload.privacy", { days: limits.retention_days }) }}</p>
      <p v-if="error" class="rounded-v2-md bg-v2-problem-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-problem" role="alert" data-testid="photo-import-upload-error">{{ error }}</p>
      <div class="flex flex-wrap items-center gap-v2-12">
        <UiButton :disabled="!canSend" :loading="busy" data-testid="photo-import-send" @click="send">
          <Send class="size-4" aria-hidden="true" /> {{ t("photoImport.upload.send") }}
        </UiButton>
        <span v-if="busy" class="text-v2-caption text-v2-muted" aria-live="polite">{{ t("photoImport.upload.sending", { n: Math.round(progress * 100) }) }}</span>
      </div>
    </template>
    <OrphanStepUpModal :open="stepUp.open.value" @verified="stepUp.verified" @close="stepUp.cancel" />
  </div>
</template>
