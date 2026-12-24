import { computed, shallowRef } from "vue";
import { onSharedDeviceChange, setSharedDevice } from "~/utils/deviceStorage";
import { isClient } from "~/utils/env";
import { onLocalSignOut } from "~/utils/signOutHooks";
import { createAssessmentCollector, type AssessmentCollectApi, type AssessmentCollector } from "~/utils/assessments/queue";

/** One collector per person and organization in this tab (an organization switch keeps the other's queue). */
const collectors = new Map<string, AssessmentCollector>();
const current = shallowRef<AssessmentCollector | null>(null);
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
 * Phone collection of household assessments (`/assessments/collect`) for the signed-in person in the open
 * organization: the rounds (cached for offline use), the device queue and its sync. Whether this device is shared
 * comes from the server (`GET /assessments/device`). Unknown (offline) means memory only, unless this person's database
 * already exists: only a device that is not shared ever writes one.
 */
export function useAssessmentCollect() {
  const api = useApi();
  const charity = useCharity();
  const me = useCurrentUser();
  wire();

  function httpApi(charityId: string): AssessmentCollectApi {
    const base = `/charities/${charityId}`;
    return {
      rounds: () => api.get(`${base}/assessment-rounds`),
      deviceShared: async () => {
        const { device } = await api.get<{ device: { shared: boolean } }>(`${base}/assessments/device`);
        setSharedDevice(device.shared);
        return device.shared;
      },
      sync: (items) => api.post(`${base}/assessments/sync`, { items }),
    };
  }

  async function ready(): Promise<AssessmentCollector | null> {
    const charityId = charity.current.value?.id;
    const userId = (await me.ensure())?.id;
    if (!charityId || !userId) return null;
    const key = `${userId}:${charityId}`;
    let collector = collectors.get(key);
    if (!collector) {
      collector = createAssessmentCollector(httpApi(charityId), { userId, charityId });
      collectors.set(key, collector);
    }
    current.value = collector;
    return collector;
  }

  const unsent = computed(() => current.value?.entries.value.length ?? 0);
  return { collector: current, ready, unsent };
}
