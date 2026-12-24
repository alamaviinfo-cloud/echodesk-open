import { computed, getCurrentInstance, onBeforeUnmount, ref, watch } from "vue";
import type { PhotoImportDraftStatus, PhotoImportDraftSummary, PhotoImportStatus } from "~/types/photoImport";
import { usePhotoImport } from "~/composables/usePhotoImport";
import { useCharityReload } from "~/composables/useCharityReload";
import { isWorking, POLL_MS } from "~/utils/photoImport";

/**
 * `/orphans/photo-import`'s reads: the feature's status for this person and organization, and my drafts (polled while
 * one is queued or being read). Tenant: a switch drops
 * the status, the drafts and the polling in its own tick (`onSwitch` lets the page drop its own state) and reads
 * again after the new permissions are set; an answer of the organization before is thrown away.
 */
export function usePhotoImportList(options: { onSwitch?: () => void } = {}) {
  const charity = useCharity();
  const client = usePhotoImport();
  const charityId = computed(() => charity.current.value?.id ?? "");

  const status = ref<PhotoImportStatus | null>(null);
  const statusError = ref<string | null>(null);
  const forbidden = ref(false);
  const drafts = ref<PhotoImportDraftSummary[]>([]);
  const draftsLoading = ref(true);
  const draftsError = ref<string | null>(null);
  const statusFilter = ref<PhotoImportDraftStatus | "">("");
  let timer: ReturnType<typeof setTimeout> | null = null;

  function stopPolling() {
    if (timer) clearTimeout(timer);
    timer = null;
  }
  if (getCurrentInstance()) onBeforeUnmount(stopPolling);

  function forget() {
    stopPolling();
    [status.value, statusError.value, forbidden.value] = [null, null, false];
    [drafts.value, draftsLoading.value, draftsError.value] = [[], true, null];
    options.onSwitch?.();
  }
  const switches = useCharityReload({ charityId: () => charityId.value, clear: forget, reload: () => void load() });

  async function loadStatus() {
    if (!charityId.value) return;
    const owned = switches.mark();
    try {
      const answer = await client.status();
      if (!owned()) return;
      status.value = answer;
      statusError.value = null;
      forbidden.value = false;
    } catch (err) {
      if (!owned()) return;
      // A 403 is "no permission" unless it is the module gate's own refusal (its message says why).
      const refusal = err as { status?: number; detail?: unknown } | null;
      forbidden.value = refusal?.status === 403 && refusal?.detail !== "error.platform.module_disabled";
      statusError.value = client.resolveError(err);
    }
  }

  async function loadDrafts(quiet = false) {
    if (!charityId.value) return;
    stopPolling();
    const owned = switches.mark();
    if (!quiet) draftsLoading.value = true;
    try {
      const answer = await client.drafts({ status: statusFilter.value });
      if (!owned()) return;
      drafts.value = answer;
      draftsError.value = null;
    } catch (err) {
      if (!owned()) return;
      if (!quiet) draftsError.value = client.resolveError(err);
    } finally {
      if (owned()) draftsLoading.value = false;
    }
    // Queued and reading drafts change on their own: ask again until none is left.
    if (drafts.value.some((draft) => isWorking(draft.status))) timer = setTimeout(() => void loadDrafts(true), POLL_MS);
  }

  async function load() {
    await loadStatus();
    if (status.value) await loadDrafts();
  }

  // The first organization known; a later switch reads again through `useCharityReload`.
  watch(charityId, (id, before) => {
    if (id && !before) void load();
  }, { immediate: true });
  watch(statusFilter, () => void loadDrafts());

  /** After a send: all statuses again, the new status (today's pages) and the drafts quietly. */
  function afterUpload() {
    statusFilter.value = "";
    void loadStatus();
    void loadDrafts(true);
  }

  return { status, statusError, forbidden, drafts, draftsLoading, draftsError, statusFilter, load, loadDrafts, afterUpload };
}
