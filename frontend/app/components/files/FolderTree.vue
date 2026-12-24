<script setup lang="ts">
import { reactive, useId } from "vue";
import { Folder, FolderOpen } from "lucide-vue-next";
import type { FileFolder, FolderTreeAction } from "~/types";
import FolderTreeNode from "./FolderTreeNode.vue";

const props = defineProps<{
  charityId: string;
  /** Nested tree from GET /folders/tree. */
  folders: FileFolder[];
  selectedId: string | null;
  canEdit: boolean;
}>();

const emit = defineEmits<{ select: [id: string | null]; changed: [] }>();

const { t } = useI18n();

const dialog = useConfirm();
const formId = useId();
const api = useApi();
const toast = useToast();

// ── Name prompt (create / rename) ──

const prompt = reactive({
  open: false,
  mode: "create" as "create" | "rename",
  name: "",
  parentId: null as string | null,
  folder: null as FileFolder | null,
  saving: false,
});

function openCreate(parentId: string | null) {
  prompt.mode = "create";
  prompt.name = "";
  prompt.parentId = parentId;
  prompt.folder = null;
  prompt.open = true;
}

function openRename(folder: FileFolder) {
  prompt.mode = "rename";
  prompt.name = folder.name;
  prompt.folder = folder;
  prompt.open = true;
}

defineExpose({ openCreate });

async function submitPrompt() {
  const name = prompt.name.trim();
  if (!name || prompt.saving) return;
  prompt.saving = true;
  try {
    if (prompt.mode === "create") {
      await api.post<FileFolder>(`/charities/${props.charityId}/folders`, {
        name,
        parent_id: prompt.parentId,
      });
      toast.success(t("files.folderCreated"));
    } else if (prompt.folder) {
      await api.patch<FileFolder>(`/charities/${props.charityId}/folders/${prompt.folder.id}`, { name });
      toast.success(t("files.folderRenamed"));
    }
    prompt.open = false;
    emit("changed");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    prompt.saving = false;
  }
}

// ── Node actions ──

async function removeFolder(folder: FileFolder) {
  if (!(await dialog.confirm({ message: t("files.deleteFolderConfirm"), danger: true, confirmText: t("common.delete"), subject: folder.name }))) return;
  try {
    await api.delete(`/charities/${props.charityId}/folders/${folder.id}`);
    toast.success(t("files.folderDeleted"));
    if (props.selectedId === folder.id) emit("select", null);
    emit("changed");
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function onAction(action: FolderTreeAction) {
  switch (action.type) {
    case "create-child":
      openCreate(action.folder.id);
      break;
    case "rename":
      openRename(action.folder);
      break;
    case "delete":
      removeFolder(action.folder);
      break;
  }
}
</script>

<template>
  <nav :aria-label="t('files.folderTree')">
    <button
      type="button"
      data-testid="folder-all"
      class="flex w-full items-center gap-1.5 rounded-lg px-1.5 py-1.5 text-left text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :class="selectedId === null ? 'bg-primary-50 font-medium text-primary-700' : 'text-slate-600 hover:bg-slate-50'"
      :aria-current="selectedId === null ? 'true' : undefined"
      @click="emit('select', null)"
    >
      <component
        :is="selectedId === null ? FolderOpen : Folder"
        class="size-4 shrink-0"
        :class="selectedId === null ? 'text-primary-600' : 'text-slate-500'"
        aria-hidden="true"
      />
      {{ t("files.allFiles") }}
    </button>

    <ul class="mt-2 space-y-0.5">
      <FolderTreeNode
        v-for="folder in folders"
        :key="folder.id"
        :folder="folder"
        :selected-id="selectedId"
        :can-edit="canEdit"
        @select="emit('select', $event)"
        @action="onAction"
      />
    </ul>

    <p v-if="folders.length === 0" class="mt-3 px-1.5 text-xs text-muted-foreground">
      {{ t("files.noFolders") }}
    </p>

    <!-- Create / rename prompt -->
    <UiModal
      :open="prompt.open"
      :title="prompt.mode === 'create' ? t('files.newFolder') : t('files.rename')"
      @close="prompt.open = false"
    >
      <form :id="formId" class="space-y-4" @submit.prevent="submitPrompt">
        <UiFormField :label="t('files.folderName')" required>
          <UiInput v-model="prompt.name" />
        </UiFormField>
      </form>
      <template #footer>
        <UiButton variant="outline" @click="prompt.open = false">{{ t("common.cancel") }}</UiButton>
        <UiButton
          :loading="prompt.saving"
          :disabled="!prompt.name.trim()"
          type="submit"
          :form="formId"
          data-testid="folder-prompt-submit"
        >
          {{ prompt.mode === "create" ? t("common.create") : t("common.save") }}
        </UiButton>
      </template>
    </UiModal>
  </nav>
</template>
