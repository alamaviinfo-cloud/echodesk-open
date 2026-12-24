<script setup lang="ts">
import { FolderPlus, Upload } from "lucide-vue-next";
import type { FileListHandle, FilesPageState, FolderTreeHandle } from "~/composables/useFilesPage";
import { useRecordPanel } from "~/composables/useRecordPanel";
import FileBulkActions from "./FileBulkActions.vue";
import FileList from "./FileList.vue";
import FileUploadModal from "./FileUploadModal.vue";
import FilesCamTree from "./FilesCamTree.vue";
import FolderTree from "./FolderTree.vue";

/**
 * `/files`: upload is the one primary action, the folder tree is the sheet's left column (a disclosure on top below
 * `lg`), the files are rows with the open file beside them (`?item=`).
 */
const props = defineProps<{ page: FilesPageState }>();
const {
  charityId, canUpload, canEditFiles, canDeleteFiles, showUpload, fileList, folderTree, tree, treeLoading, treeLoaded, treeError,
  selectedFolderId, selectedFiles, listContext,
} = props.page;

const { t } = useI18n();
const panel = useRecordPanel({ ids: () => fileList.value?.fileIds ?? [] });

const setFileList = (el: unknown) => (fileList.value = el as FileListHandle | null);
const setFolderTree = (el: unknown) => (folderTree.value = el as FolderTreeHandle | null);
</script>

<template>
  <div>
    <PageHeader :title="t('files.title')" :description="t('files.subtitle')">
      <template #actions>
        <UiButton v-if="canEditFiles" variant="outline" :disabled="!folderTree" data-testid="new-folder" @click="folderTree?.openCreate(selectedFolderId)">
          <FolderPlus class="size-4" aria-hidden="true" /> {{ t("files.newFolder") }}
        </UiButton>
        <UiButton v-if="canUpload" data-testid="open-upload" @click="showUpload = true">
          <Upload class="size-4" aria-hidden="true" /> {{ t("files.upload") }}
        </UiButton>
      </template>
    </PageHeader>

    <div v-if="charityId" class="flex flex-col gap-v2-16 lg:flex-row lg:items-start lg:gap-v2-24">
      <FilesCamTree :folders="tree" :selected-id="selectedFolderId">
        <UiSkeletonList v-if="!treeLoaded" variant="list" :rows="4" />
        <UiErrorState v-else-if="treeError && tree.length === 0" compact :retrying="treeLoading" @retry="page.fetchTree" />
        <FolderTree
          v-else
          :ref="setFolderTree"
          :charity-id="charityId"
          :folders="tree"
          :selected-id="selectedFolderId"
          :can-edit="canEditFiles"
          @select="selectedFolderId = $event"
          @changed="page.refreshAll"
        />
      </FilesCamTree>

      <div class="w-full min-w-0 flex-1">
        <FileBulkActions
          v-if="selectedFiles.length > 0"
          :charity-id="charityId"
          :files="selectedFiles"
          :folders="tree"
          :can-edit="canEditFiles"
          :can-delete="canDeleteFiles"
          @done="page.refreshAll"
          @clear="fileList?.clearSelection()"
        />
        <FileList
          :ref="setFileList"
          :charity-id="charityId"
          :context-query="listContext"
          :can-edit="canEditFiles"
          :can-delete="canDeleteFiles"
          :can-upload="canUpload"
          :folders="tree"
          :selectable="canEditFiles || canDeleteFiles"
          :panel="panel"
          @selection="selectedFiles = $event"
        />
      </div>
    </div>

    <FileUploadModal
      v-if="charityId"
      :charity-id="charityId"
      :open="showUpload"
      :context-query="selectedFolderId ? { folder_id: selectedFolderId } : undefined"
      :folders="tree"
      @uploaded="fileList?.refresh()"
      @close="showUpload = false"
    />
  </div>
</template>
