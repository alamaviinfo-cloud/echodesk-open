<script setup lang="ts">
import { computed, ref, useId, watch } from "vue";
import { Upload } from "lucide-vue-next";
import type { CharityFile, FileFolder, UploadQueueItem } from "~/types";
import FileDropzone from "./FileDropzone.vue";
import FileFolderSelect from "./FileFolderSelect.vue";
import FileUploadQueue from "./FileUploadQueue.vue";
import { isRetryableUpload } from "~/utils/uploadErrors";

/** Mirrors the backend limit (api/files/routes.py MAX_FILE_SIZE). */
const MAX_SIZE_MB = 25;

const props = defineProps<{
  charityId: string;
  open: boolean;
  contextQuery?: Record<string, string>;
  /** When provided, a folder select is included in the form. */
  folders?: FileFolder[];
}>();

/**
 * `uploaded` fires once per session with every file that landed: when the
 * whole queue succeeded (the modal then closes), or when the user closes it
 * after a partial upload — so parents refresh once, not once per file.
 */
const emit = defineEmits<{ uploaded: [files: CharityFile[]]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const formId = useId();

const queue = ref<UploadQueueItem[]>([]);
const tags = ref<string[]>([]);
const note = ref("");
const expiresAt = ref("");
const isSensitive = ref(false);
const folderId = ref("");
const running = ref(false);

let nextKey = 0;
// Bumped when the modal closes: a batch still awaiting a request sees the
// change and stops after that file instead of uploading the rest.
let session = 0;
let landed: CharityFile[] = [];
let confirmingClose = false;

const showFolderSelect = computed(() => (props.folders?.length ?? 0) > 0);
const queuedCount = computed(() => queue.value.filter((item) => item.status === "queued").length);
const failedCount = computed(() => queue.value.filter((item) => item.status === "failed").length);
const hasUnsent = computed(() =>
  queue.value.some((item) => item.status === "queued" || (item.status === "failed" && item.retryable)),
);

watch(
  () => props.open,
  (open) => {
    if (open) reset();
    else if (running.value || landed.length > 0) endSession();
  },
  { immediate: true },
);

// Tenant: a charity switch ends the batch at once and forgets the queue picked in the organization left.
watch(
  () => props.charityId,
  () => {
    landed = [];
    reset();
  },
  { flush: "sync" },
);

function reset() {
  session += 1;
  queue.value = [];
  landed = [];
  running.value = false;
  tags.value = [];
  note.value = "";
  expiresAt.value = "";
  isSensitive.value = false;
  folderId.value = props.contextQuery?.folder_id ?? "";
}

function addFiles(files: File[]) {
  const limit = MAX_SIZE_MB * 1024 * 1024;
  const added = files.map<UploadQueueItem>((file) => {
    const tooLarge = file.size > limit;
    return {
      key: ++nextKey,
      file,
      name: file.name,
      status: tooLarge ? "failed" : "queued",
      error: tooLarge ? api.resolveError({ detail: "error.files.too_large" }) : "",
      retryable: !tooLarge,
    };
  });
  queue.value = [...queue.value, ...added];
}

function findItem(key: number): UploadQueueItem | undefined {
  return queue.value.find((item) => item.key === key);
}

function rename(key: number, name: string) {
  const item = findItem(key);
  if (item) item.name = name;
}

function removeItem(key: number) {
  queue.value = queue.value.filter((item) => item.key !== key);
}

/** Where a batch goes, fixed when it starts: a later charity or folder change never redirects the rest of it. */
interface UploadTarget {
  charityId: string;
  context: Record<string, string>;
}

function buildForm(item: UploadQueueItem, target: UploadTarget): FormData {
  const fd = new FormData();
  fd.append("file", item.file);
  fd.append("name", item.name.trim() || item.file.name);
  if (tags.value.length > 0) fd.append("tags", tags.value.join(","));
  if (note.value.trim()) fd.append("note", note.value.trim());
  if (expiresAt.value) fd.append("expires_at", expiresAt.value);
  if (isSensitive.value) fd.append("is_sensitive", "true");
  // The folder select (when rendered) owns folder_id — drop any context duplicate.
  const context = { ...target.context };
  if (showFolderSelect.value) delete context.folder_id;
  for (const [key, value] of Object.entries(context)) fd.append(key, value);
  if (showFolderSelect.value && folderId.value) fd.append("folder_id", folderId.value);
  return fd;
}

async function uploadOne(item: UploadQueueItem, target: UploadTarget): Promise<CharityFile | null> {
  item.status = "uploading";
  item.error = "";
  item.progress = 0;
  try {
    const created = await api.upload<CharityFile>(`/charities/${target.charityId}/files`, buildForm(item, target), (fraction) => {
      item.progress = fraction;
      // Every byte is out: the server now checks the file for viruses before it answers.
      if (fraction >= 1 && item.status === "uploading") item.status = "scanning";
    });
    item.status = "done";
    return created;
  } catch (err) {
    item.status = "failed";
    item.error = api.resolveError(err);
    // An infected, oversized or refused type stays failed; a scanner outage or a dropped connection can retry.
    item.retryable = isRetryableUpload(err);
    return null;
  }
}

/** Uploads one file at a time; a failure is recorded on its row and the rest continue. */
async function run(items: UploadQueueItem[]) {
  if (running.value || items.length === 0) return;
  const batch = session;
  const target: UploadTarget = { charityId: props.charityId, context: { ...(props.contextQuery ?? {}) } };
  running.value = true;
  for (const item of items) {
    if (batch !== session || props.charityId !== target.charityId) break;
    if (item.status !== "queued") continue;
    const created = await uploadOne(item, target);
    if (!created) continue;
    if (batch === session) landed.push(created);
    else if (props.charityId === target.charityId) emit("uploaded", [created]); // finished after the modal was closed
  }
  if (batch !== session) return;
  running.value = false;
  finishBatch();
}

function finishBatch() {
  if (failedCount.value > 0) {
    toast.error(t("files.uploadFailedCount", { n: failedCount.value }));
    return;
  }
  if (queuedCount.value > 0 || landed.length === 0) return;
  toast.success(landed.length === 1 ? t("files.uploaded") : t("files.uploadedCount", { n: landed.length }));
  endSession();
  emit("close");
}

function submit() {
  void run(queue.value.filter((item) => item.status === "queued"));
}

function retry(key: number) {
  const item = findItem(key);
  if (!item || running.value) return;
  item.status = "queued";
  item.error = "";
  void run([item]);
}

function endSession() {
  session += 1;
  running.value = false;
  if (landed.length > 0) emit("uploaded", landed);
  landed = [];
}

async function requestClose() {
  if (confirmingClose) return;
  if (running.value || hasUnsent.value) {
    confirmingClose = true;
    const leave = await dialog.confirm(
      running.value
        ? {
            title: t("files.uploadCloseTitle"),
            message: t("files.uploadCloseMessage"),
            confirmText: t("files.stopUploading"),
            cancelText: t("files.keepUploading"),
            danger: true,
          }
        : {
            title: t("common.discardTitle"),
            message: t("files.uploadDiscardMessage"),
            confirmText: t("common.discard"),
            cancelText: t("common.keepEditing"),
            danger: true,
          },
    );
    confirmingClose = false;
    if (!leave) return;
  }
  endSession();
  emit("close");
}
</script>

<template>
  <UiModal :open="open" :title="t('files.upload')" size="lg" :guard="false" @close="requestClose">
    <form :id="formId" class="space-y-4" @submit.prevent="submit">
      <FileDropzone :disabled="running" :max-size-mb="MAX_SIZE_MB" @add="addFiles" />

      <FileUploadQueue
        v-if="queue.length > 0"
        :items="queue"
        :locked="running"
        @rename="rename"
        @retry="retry"
        @remove="removeItem"
      />

      <p v-if="queue.length > 1" class="text-xs text-muted-foreground">{{ t("files.batchDetailsHint") }}</p>

      <UiFormField v-if="showFolderSelect" :label="t('files.folder')">
        <FileFolderSelect v-model="folderId" :folders="folders ?? []" :disabled="running" data-testid="upload-folder-select" />
      </UiFormField>

      <UiFormField :label="t('files.tags')">
        <UiTagInput v-model="tags" :placeholder="t('files.tagsPlaceholder')" :disabled="running" />
      </UiFormField>

      <UiFormField :label="t('files.note')">
        <UiTextarea v-model="note" :rows="2" :disabled="running" />
      </UiFormField>

      <UiFormField :label="t('files.expiresAt')">
        <UiInput v-model="expiresAt" type="date" :disabled="running" />
      </UiFormField>

      <label class="flex cursor-pointer items-start gap-2">
        <input
          v-model="isSensitive"
          type="checkbox"
          class="mt-0.5 rounded border-input text-primary focus:ring-ring"
          :disabled="running"
        />
        <span>
          <span class="block text-sm">{{ t("files.sensitive") }}</span>
          <span class="block text-xs text-muted-foreground">{{ t("files.sensitiveHint") }}</span>
        </span>
      </label>
    </form>

    <template #footer>
      <UiButton variant="outline" data-testid="upload-cancel" @click="requestClose">
        {{ queuedCount > 0 || running ? t("common.cancel") : t("common.close") }}
      </UiButton>
      <UiButton
        type="submit"
        :form="formId"
        :loading="running"
        :disabled="queuedCount === 0"
        data-testid="upload-submit"
      >
        <Upload v-if="!running" class="size-4" aria-hidden="true" />
        {{ t("files.uploadFiles", { n: queuedCount }) }}
      </UiButton>
    </template>
  </UiModal>
</template>
