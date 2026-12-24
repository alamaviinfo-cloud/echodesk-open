import { computed, ref, watch } from "vue";
import type { CharityFile, FileFolder } from "~/types";

export interface FileListHandle {
  refresh: () => Promise<void>;
  clearSelection: () => void;
  fileIds?: string[];
}
export interface FolderTreeHandle {
  openCreate: (parentId: string | null) => void;
}

/**
 * State of `/files`: folder tree and selection. A switch to another organization drops all of it in the same tick (and
 * closes the upload form); an answer that arrives for the organization left is thrown away.
 */
export function useFilesPage() {
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();

  const charityId = computed(() => charity.current.value?.id);
  const canUpload = computed(() => charity.hasPermission("files.upload"));
  const canEditFiles = computed(() => charity.hasPermission("files.edit"));
  const canDeleteFiles = computed(() => charity.hasPermission("files.delete"));

  const showUpload = ref(false);
  const fileList = ref<FileListHandle | null>(null);
  const folderTree = ref<FolderTreeHandle | null>(null);

  const tree = ref<FileFolder[]>([]);
  const treeLoading = ref(true);
  const treeLoaded = ref(false);
  const treeError = ref(false);
  const selectedFolderId = ref<string | null>(null);
  const selectedFiles = ref<CharityFile[]>([]);

  /** Still the organization a request was sent for. */
  const stillIn = (id: string) => charityId.value === id;

  async function fetchTree() {
    const id = charityId.value;
    if (!id) return;
    treeLoading.value = true;
    try {
      const folders = await api.get<FileFolder[]>(`/charities/${id}/folders/tree`);
      if (!stillIn(id)) return;
      tree.value = folders;
      treeError.value = false;
    } catch (err) {
      if (!stillIn(id)) return;
      treeError.value = true;
      if (treeLoaded.value) toast.error(api.resolveError(err));
    } finally {
      if (stillIn(id)) {
        treeLoading.value = false;
        treeLoaded.value = true;
      }
    }
  }

  function dropCharityState() {
    tree.value = [];
    treeLoaded.value = false;
    treeLoading.value = true;
    treeError.value = false;
    selectedFolderId.value = null;
    selectedFiles.value = [];
    showUpload.value = false;
  }

  // charityId hydrates async on full page loads: fetch as soon as it is available. `sync`: on a switch nothing of the
  // organization left stays on screen for a render.
  watch(
    charityId,
    (id, before) => {
      if (before && id !== before) dropCharityState();
      if (id) void fetchTree();
    },
    { immediate: true, flush: "sync" },
  );

  const listContext = computed((): Record<string, string> => (selectedFolderId.value ? { folder_id: selectedFolderId.value } : {}));

  // Folder changes and bulk actions may move files: refresh both panes.
  async function refreshAll() {
    await Promise.all([fetchTree(), fileList.value?.refresh()]);
  }

  return {
    charityId, canUpload, canEditFiles, canDeleteFiles, showUpload, fileList, folderTree,
    tree, treeLoading, treeLoaded, treeError, selectedFolderId, selectedFiles, fetchTree, listContext, refreshAll,
  };
}

export type FilesPageState = ReturnType<typeof useFilesPage>;
