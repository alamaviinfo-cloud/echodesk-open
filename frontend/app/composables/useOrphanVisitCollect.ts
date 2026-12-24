import { computed, shallowRef } from "vue";
import type { VisitFileOption } from "~/types/orphanWorkflow";
import type { OrphanDetail, OrphanPage } from "~/types/orphans";
import { onSharedDeviceChange, setSharedDevice } from "~/utils/deviceStorage";
import { isClient } from "~/utils/env";
import { createOfflineCollector, type OfflineCollectApi } from "~/utils/offlineQueue";
import { orphanListQuery } from "~/utils/orphans";
import {
  orphanVisitDbName, storedVisitFile, VISIT_SYNC_BATCH, VISITABLE_STATUSES, visitFileOption, visitSyncAdapter, type QueuedVisit,
  type VisitSyncItem,
} from "~/utils/orphanVisits";
import { onLocalSignOut } from "~/utils/signOutHooks";

function makeCollector(api: OfflineCollectApi<VisitFileOption, VisitSyncItem>, ids: { userId: string; charityId: string }) {
  return createOfflineCollector<VisitFileOption, VisitSyncItem, QueuedVisit>(api, orphanVisitDbName(ids.userId, ids.charityId), VISIT_SYNC_BATCH, {
    stored: storedVisitFile,
  });
}
export type OrphanVisitCollector = ReturnType<typeof makeCollector>;

/** One collector per person and organization in this tab (an organization switch keeps the other's queue). */
const collectors = new Map<string, OrphanVisitCollector>();
const current = shallowRef<OrphanVisitCollector | null>(null);
let wired = false;

function wire() {
  if (wired || !isClient) return;
  wired = true;
  const resume = () => void current.value?.sync();
  window.addEventListener("online", resume);
  window.addEventListener("pageshow", resume);
  document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && resume());
  window.addEventListener("beforeunload", (event) => {
    const unstored = [...collectors.values()].some((c) => !c.persistent.value && c.entries.value.length > 0);
    if (unstored) event.preventDefault();
  });
  onLocalSignOut(() => {
    for (const collector of collectors.values()) collector.dispose();
    collectors.clear();
    current.value = null;
  });
  onSharedDeviceChange((value) => {
    if (value === true) for (const collector of collectors.values()) collector.toMemory();
  });
}

/**
 * Phone visits of orphan files (`/orphans/visits/collect`) for the signed-in field worker: my open files (on screen
 * number · name · next visit; the device copy for an offline reload keeps no name), the device queue and its sync, through the offline queue the
 * household assessments use (`utils/offlineQueue.ts`). Whether this device is shared comes from the
 * assessments module's device answer (`GET /assessments/device`); the orphans module has no device route of its own,
 * so without it (no assessments permission, offline) the answer is unknown: memory only unless this person's visit
 * database already exists.
 */
export function useOrphanVisitCollect() {
  const api = useApi();
  const charity = useCharity();
  const me = useCurrentUser();
  wire();

  function httpApi(charityId: string): OfflineCollectApi<VisitFileOption, VisitSyncItem> {
    const base = `/charities/${charityId}`;
    const query = orphanListQuery({ worker: "me", status: [...VISITABLE_STATUSES], ordering: "next_visit", page_size: 200 });
    return {
      list: async () =>
        (await api.get<OrphanPage>(`${base}/orphans?${query}`)).items.map(visitFileOption),
      deviceShared: async () => {
        const { device } = await api.get<{ device: { shared: boolean } }>(`${base}/assessments/device`);
        setSharedDevice(device.shared);
        return device.shared;
      },
      ...visitSyncAdapter({
        visit: (orphanId, body) => api.post(`${base}/orphans/${orphanId}/visits`, body),
        wellbeing: (orphanId, body) => api.post(`${base}/orphans/${orphanId}/wellbeing`, body),
      }),
    };
  }

  async function ready(): Promise<OrphanVisitCollector | null> {
    const charityId = charity.current.value?.id;
    const userId = (await me.ensure())?.id;
    if (!charityId || !userId) return null;
    const key = `${userId}:${charityId}`;
    let collector = collectors.get(key);
    if (!collector) {
      collector = makeCollector(httpApi(charityId), { userId, charityId });
      collectors.set(key, collector);
    }
    current.value = collector;
    return collector;
  }

  /**
   * A file opened from its own page (`?orphan=<id>`) that is not one of mine: offered when this person may record a
   * visit on it — an `orphans.edit` holder on any open file (the server's rule, `can.edit`). Online only and kept in
   * this tab's memory alone, never in the device's list.
   */
  async function fileFor(orphanId: string): Promise<VisitFileOption | null> {
    const charityId = charity.current.value?.id;
    if (!charityId || !orphanId) return null;
    try {
      const detail = await api.get<OrphanDetail>(`/charities/${charityId}/orphans/${orphanId}`);
      if (!detail.can.edit || !VISITABLE_STATUSES.includes(detail.status)) return null;
      return visitFileOption(detail);
    } catch {
      return null;
    }
  }

  const unsent = computed(() => current.value?.entries.value.length ?? 0);
  return { collector: current, ready, unsent, fileFor };
}
