<script setup lang="ts">
import { computed, ref, useId } from "vue";
import { FolderInput, Tags, Trash2, X } from "lucide-vue-next";
import type { CharityFile, FileFolder } from "~/types";
import FileFolderSelect from "./FileFolderSelect.vue";

/** Actions on the selected files, one request for the whole selection. */
const props = defineProps<{
  charityId: string;
  files: CharityFile[];
  folders: FileFolder[];
  canEdit: boolean;
  canDelete: boolean;
}>();

const emit = defineEmits<{ done: []; clear: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const formId = useId();

const busy = ref(false);
const mode = ref<"move" | "tag" | null>(null);
const targetFolder = ref("");
const newTags = ref<string[]>([]);

const count = computed(() => props.files.length);

interface BulkResult {
  ok: number;
  failed: number;
}

function report(result: BulkResult, successKey: string) {
  if (result.failed === 0) toast.success(t(successKey, { n: result.ok }));
  else if (result.ok === 0) toast.error(t("files.bulkAllFailed", { n: result.failed }));
  else toast.warning(t("files.bulkPartial", { ok: result.ok, failed: result.failed }));
}

type BulkPayload = { action: "delete" } | { action: "move"; folder_id: string | null } | { action: "tag"; tags: string[] };

/** One request for the whole selection; the server reports which ids failed. */
async function run(successKey: string, payload: BulkPayload) {
  if (busy.value || count.value === 0) return;
  busy.value = true;
  try {
    const res = await api.post<{ succeeded: string[]; failed: string[] }>(`/charities/${props.charityId}/files/bulk`, {
      ids: props.files.map((file) => file.id),
      ...payload,
    });
    report({ ok: res.succeeded.length, failed: res.failed.length }, successKey);
    mode.value = null;
    emit("done");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}

async function deleteSelected() {
  const confirmed = await dialog.confirm({
    title: t("files.bulkDeleteTitle", { n: count.value }),
    message: t("files.bulkDeleteMessage", { n: count.value }),
    confirmText: t("common.delete"),
    danger: true,
    subject: t("files.cam.nFiles", { n: count.value }),
  });
  if (!confirmed) return;
  await run("files.bulkDeleted", { action: "delete" });
}

function openMode(next: "move" | "tag") {
  targetFolder.value = "";
  newTags.value = [];
  mode.value = next;
}

async function submitMode() {
  if (mode.value === "move") {
    // An empty choice moves the files out of any folder (to the root).
    await run("files.bulkMoved", { action: "move", folder_id: targetFolder.value || null });
  } else if (mode.value === "tag" && newTags.value.length > 0) {
    await run("files.bulkTagged", { action: "tag", tags: newTags.value });
  }
}

</script>

<template>
  <div
    data-testid="bulk-bar"
    class="mb-3 flex flex-wrap items-center gap-2 rounded-xl border border-primary-200 bg-primary-50/70 px-3 py-2"
    :aria-busy="busy"
  >
    <span class="text-sm font-medium text-primary-700" aria-live="polite">{{ t("files.selectedCount", { n: count }) }}</span>
    <UiButton size="sm" variant="ghost" data-testid="bulk-clear" @click="emit('clear')">
      <X class="size-3.5" aria-hidden="true" /> {{ t("files.clearSelection") }}
    </UiButton>
    <div class="ml-auto flex flex-wrap items-center gap-2">
      <template v-if="canEdit">
        <UiButton size="sm" variant="outline" :disabled="busy" data-testid="bulk-move" @click="openMode('move')">
          <FolderInput class="size-3.5" aria-hidden="true" /> {{ t("files.moveToFolder") }}
        </UiButton>
        <UiButton size="sm" variant="outline" :disabled="busy" data-testid="bulk-tag" @click="openMode('tag')">
          <Tags class="size-3.5" aria-hidden="true" /> {{ t("files.addTags") }}
        </UiButton>
      </template>
      <UiButton v-if="canDelete" size="sm" variant="outline" :loading="busy && mode === null" data-testid="bulk-delete" @click="deleteSelected">
        <Trash2 class="size-3.5 text-red-600" aria-hidden="true" /> {{ t("common.delete") }}
      </UiButton>
    </div>

    <UiModal
      :open="mode !== null"
      :title="mode === 'move' ? t('files.moveFilesTitle', { n: count }) : t('files.addTagsTitle', { n: count })"
      size="sm"
      @close="mode = null"
    >
      <form :id="formId" class="space-y-4" @submit.prevent="submitMode">
        <UiFormField v-if="mode === 'move'" :label="t('files.targetFolder')">
          <FileFolderSelect v-model="targetFolder" :folders="folders" data-testid="bulk-folder-select" />
        </UiFormField>
        <UiFormField v-else :label="t('files.tags')" :hint="t('files.addTagsHint')">
          <UiTagInput v-model="newTags" :placeholder="t('files.tagsPlaceholder')" />
        </UiFormField>
      </form>
      <template #footer>
        <UiButton variant="outline" @click="mode = null">{{ t("common.cancel") }}</UiButton>
        <UiButton
          type="submit"
          :form="formId"
          :loading="busy"
          :disabled="mode === 'tag' && newTags.length === 0"
          data-testid="bulk-submit"
        >
          {{ mode === "move" ? t("files.moveToFolder") : t("files.addTags") }}
        </UiButton>
      </template>
    </UiModal>
  </div>
</template>
