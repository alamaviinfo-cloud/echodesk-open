<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, watch } from "vue";
import type { CharityFile, CharityFileList, FileFolder } from "~/types";
import { FRESH_FILE_LINK } from "~/utils/privateFiles";
import type { RecordPanel } from "~/composables/useRecordPanel";
import FileCamList from "./FileCamList.vue";
import FilePanel from "./FilePanel.vue";
import FileListToolbar from "./FileListToolbar.vue";
import { useFileSave } from "~/composables/useFileSave";

const props = defineProps<{
  charityId: string;
  contextQuery?: Record<string, string>;
  canEdit: boolean;
  canDelete: boolean;
  /** Without upload rights the empty state doesn't tell people to upload. */
  canUpload: boolean;
  /** Folder tree: enables moving a file to another folder in the edit form. */
  folders?: FileFolder[];
  /** Shows per-row checkboxes for bulk actions. */
  selectable?: boolean;
  /** Rows open the file beside the list, where it is edited and deleted. */
  panel: RecordPanel;
}>();

const emit = defineEmits<{ selection: [files: CharityFile[]] }>();

const { t } = useI18n();
const fmt = useFormat();
const dialog = useConfirm();
const api = useApi();
const toast = useToast();

const files = ref<CharityFile[]>([]);
const count = ref(0);
const loading = ref(true);
const loaded = ref(false);
const loadError = ref(false);
// The charity whose files are on screen: the panel shows a row only of the list read in its own organization.
const loadedFor = ref("");

const search = ref("");
const expiringOnly = ref(false);
const filtersActive = computed(() => search.value.trim() !== "" || expiringOnly.value);

let searchTimer: ReturnType<typeof setTimeout> | null = null;
let requestSeq = 0;

function listPath(): string {
  const params = new URLSearchParams(props.contextQuery ?? {});
  if (search.value.trim()) params.set("q", search.value.trim());
  if (expiringOnly.value) params.set("expiring", "true");
  params.set("limit", "100");
  return `/charities/${props.charityId}/files?${params}`;
}

async function refresh() {
  const seq = ++requestSeq;
  const charityId = props.charityId;
  loading.value = true;
  try {
    const res = await api.get<CharityFileList>(listPath());
    if (seq !== requestSeq) return; // a newer filter's request superseded this one
    files.value = res.results;
    count.value = res.count;
    loadedFor.value = charityId;
    loadError.value = false;
    clearSelection();
  } catch (err) {
    if (seq !== requestSeq) return;
    loadError.value = true;
    // With rows on screen the list stays usable; tell the user the refresh failed.
    if (files.value.length > 0) toast.error(api.resolveError(err));
  } finally {
    if (seq === requestSeq) {
      loading.value = false;
      loaded.value = true;
    }
  }
}

/**
 * File links are per viewer and expire: a row about to open an old link asks for the same
 * page again, quietly (no skeleton, selection kept), and takes its fresh links.
 */
async function freshLink(id: string): Promise<string | null> {
  const charityId = props.charityId;
  const res = await api.get<CharityFileList>(listPath());
  if (charityId !== props.charityId) return null;
  const latest = new Map(res.results.map((f) => [f.id, f]));
  files.value = files.value.map((f) => {
    const next = latest.get(f.id);
    return next ? { ...f, download_url: next.download_url } : f;
  });
  return latest.get(id)?.download_url || null;
}
provide(FRESH_FILE_LINK, freshLink);

function clearFilters() {
  search.value = "";
  expiringOnly.value = false;
}

// ── Bulk selection ──

const selected = ref<string[]>([]);
const allSelected = computed(() => files.value.length > 0 && selected.value.length === files.value.length);

function emitSelection() {
  emit("selection", files.value.filter((f) => selected.value.includes(f.id)));
}

function clearSelection() {
  if (selected.value.length === 0) return;
  selected.value = [];
  emitSelection();
}

function toggleSelect(id: string) {
  selected.value = selected.value.includes(id) ? selected.value.filter((s) => s !== id) : [...selected.value, id];
  emitSelection();
}

function toggleSelectAll() {
  selected.value = allSelected.value ? [] : files.value.map((f) => f.id);
  emitSelection();
}

onMounted(refresh);
watch(expiringOnly, refresh);
// Tenant: another organization's files never stay on screen. Dropped in the tick of the switch (an older answer is
// then ignored by its sequence number); the refresh waits for the props to settle (a folder context resets with it).
watch(() => props.charityId, () => {
  requestSeq++;
  files.value = [];
  count.value = 0;
  loadedFor.value = "";
  loaded.value = false;
  loadError.value = false;
  clearSelection();
}, { flush: "sync" });
// Content compare — callers pass object literals that change identity on every re-render.
watch([() => props.charityId, () => JSON.stringify(props.contextQuery ?? {})], () => void refresh());
watch(search, () => {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(refresh, 300);
});

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer);
});

const fileIds = computed(() => files.value.map((f) => f.id));
defineExpose({ refresh, clearSelection, fileIds });

// ── Edit / delete ──

const fileSave = useFileSave(() => props.charityId, onSaved);
const deletingId = ref<string | null>(null);

async function onSaved(updated: CharityFile, moved: boolean) {
  // A move can take the file out of the folder this list is scoped to.
  if (moved) await refresh();
  else files.value = files.value.map((f) => (f.id === updated.id ? updated : f));
}

async function removeFromPanel(file: CharityFile) {
  if (deletingId.value) return;
  // Close only the deleted file's panel: a step while the delete was out leaves the next file open.
  if ((await removeFile(file)) && props.panel.id.value === file.id) props.panel.close();
}

async function removeFile(file: CharityFile): Promise<boolean> {
  // Read before the question: a switch while it is open must not send this file's id to the next organization.
  const owner = props.charityId;
  if (!(await dialog.confirm({ message: t("files.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject: file.name }))) return false;
  if (owner !== props.charityId) return false;
  deletingId.value = file.id;
  try {
    await api.delete(`/charities/${owner}/files/${file.id}`);
    // Answered after a switch: the list on screen is another organization's.
    if (owner !== props.charityId) return false;
    files.value = files.value.filter((f) => f.id !== file.id);
    count.value = Math.max(0, count.value - 1);
    if (selected.value.includes(file.id)) toggleSelect(file.id);
    toast.success(t("files.deleted"));
    return true;
  } catch (err) {
    if (owner === props.charityId) toast.error(api.resolveError(err));
    return false;
  } finally {
    deletingId.value = null;
  }
}
</script>

<template>
  <div>
    <FileListToolbar v-model:search="search" v-model:expiring="expiringOnly" />

    <UiSkeletonList v-if="!loaded" variant="table" :rows="6" />

    <UiErrorState v-else-if="loadError && files.length === 0" :retrying="loading" @retry="refresh" />

    <EmptyState
      v-else-if="files.length === 0 && filtersActive"
      variant="filtered"
      :title="t('common.noMatches')"
      :description="t('common.noMatchesHint')"
      @clear="clearFilters"
    />

    <EmptyState v-else-if="files.length === 0" :title="t('files.empty')" :description="t(canUpload ? 'files.emptyHint' : 'files.emptyHintReadonly')" />

    <template v-else>
      <FileCamList
        :panel="panel"
        :files="files"
        :selected="selected"
        :all-selected="allSelected"
        :busy="loading"
        :selectable="selectable"
        @toggle="toggleSelect"
        @toggle-all="toggleSelectAll"
      />
      <p v-if="count > files.length" class="mt-2 text-xs text-muted-foreground" data-testid="files-capped">
        {{ t("common.showingOf", { shown: fmt.number(files.length), total: fmt.number(count) }) }}
      </p>
    </template>

    <FilePanel
      :panel="panel"
      :charity-id="charityId"
      :files="files"
      :ready="loaded"
      :loaded-for="loadedFor"
      :folders="folders"
      :can-edit="canEdit"
      :can-delete="canDelete"
      :save="fileSave.save"
      :saving-id="fileSave.savingId.value"
      :deleting-id="deletingId"
      @delete="removeFromPanel"
    />
  </div>
</template>
