<script setup lang="ts">
import { Paperclip, UploadCloud } from "lucide-vue-next";
import type { TaskDetail } from "~/types";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";
import UploadScanNote from "~/components/uploads/UploadScanNote.vue";
import { isRetryableUpload } from "~/utils/uploadErrors";

const props = defineProps<{ charityId: string; task: TaskDetail; canManage: boolean }>();
const emit = defineEmits<{ updated: [task: TaskDetail] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const fileInput = ref<HTMLInputElement | null>(null);
const uploading = ref(false);

async function send(file: File) {
  uploading.value = true;
  try {
    const form = new FormData();
    form.append("file", file);
    emit("updated", await api.postFile<TaskDetail>(`/charities/${props.charityId}/tasks/${props.task.id}/attachments`, form));
  } catch (err) {
    // A scanner outage or a dropped connection can pass on a second try; an infected or oversized file cannot.
    const action = isRetryableUpload(err) ? { label: t("uploads.retryUpload"), handler: () => send(file) } : undefined;
    toast.error(api.resolveError(err), { action });
  } finally {
    uploading.value = false;
  }
}

function pick(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (fileInput.value) fileInput.value.value = "";
  if (file && !uploading.value) void send(file);
}

/** Attachment links are per viewer and expire: the task is read again for a fresh one. */
async function freshLink(attachmentId: string): Promise<string | null> {
  const detail = await api.get<TaskDetail>(`/charities/${props.charityId}/tasks/${props.task.id}`);
  emit("updated", detail);
  return detail.attachments.find((a) => a.id === attachmentId)?.file_url || null;
}
</script>

<template>
  <section>
    <h3 class="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">{{ t("tasks.attachments") }}</h3>
    <ul class="space-y-1">
      <li v-for="att in task.attachments" :key="att.id" data-testid="attachment-row">
        <PrivateFileLink
          :href="att.file_url"
          :refresh="() => freshLink(att.id)"
          class="flex min-h-8 items-center gap-2 text-sm text-primary-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <Paperclip class="size-3.5 shrink-0" aria-hidden="true" />
          <span class="min-w-0 truncate">{{ att.name }}</span>
        </PrivateFileLink>
      </li>
    </ul>
    <button
      v-if="canManage"
      type="button"
      data-testid="attachment-add"
      :disabled="uploading"
      :aria-busy="uploading || undefined"
      class="mt-2 flex w-full items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-200 px-3 py-3 text-sm font-medium text-slate-600 transition-colors hover:border-primary-400 hover:bg-primary-50/50 hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
      @click="fileInput?.click()"
    >
      <UiSpinner v-if="uploading" class="size-4" />
      <UploadCloud v-else class="size-5" aria-hidden="true" />
      {{ t("tasks.addAttachment") }}
    </button>
    <UploadScanNote v-if="canManage" :active="uploading" class="mt-1" />
    <input ref="fileInput" type="file" class="hidden" tabindex="-1" aria-hidden="true" @change="pick" />
  </section>
</template>
