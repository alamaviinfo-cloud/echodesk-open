import { computed, shallowRef } from "vue";
import type { CollectSurvey, MineOut, SyncResult } from "~/types/surveys";
import { onSharedDeviceChange, setSharedDevice } from "~/utils/deviceStorage";
import { isClient } from "~/utils/env";
import { onLocalSignOut } from "~/utils/signOutHooks";
import { createSurveyCollector, type CollectApi, type SurveyCollector } from "~/utils/surveys/collector";

/** One collector per person and organization in this tab: an organization switch keeps the other one's queue. */
const collectors = new Map<string, SurveyCollector>();
const current = shallowRef<SurveyCollector | null>(null);
let wired = false;

function httpApi(api: ReturnType<typeof useApi>, charityId: string): CollectApi {
  const base = `/charities/${charityId}/surveys`;
  return {
    mine: async () => {
      const mine = await api.get<MineOut>(`${base}/mine`);
      setSharedDevice(mine.device.shared);
      return mine;
    },
    collect: (id) => api.get<CollectSurvey>(`${base}/${id}/collect`),
    uploadMedia: (surveyId, media) => {
      const form = new FormData();
      form.append("file", new Blob([media.data], { type: media.type }), media.name);
      form.append("client_media_id", media.client_media_id);
      form.append("question_key", media.question_key);
      return api.upload<{ media_id: string }>(`${base}/${surveyId}/media`, form);
    },
    sync: (responses) => api.post<{ results: SyncResult[] }>(`${base}/sync`, { responses }),
  };
}

function everyCollector(fn: (collector: SurveyCollector) => void) {
  for (const collector of collectors.values()) fn(collector);
}

/** Device events: back online, the tab shown again, sign-out, 'Shared device', unloading with an unstored queue. */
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
    everyCollector((c) => c.dispose());
    collectors.clear();
    current.value = null;
  });
  onSharedDeviceChange((value) => value === true && everyCollector((c) => c.toMemory()));
}

/**
 * Survey collection for the signed-in person in the open organization (`/surveys/collect`): my surveys, the
 * device queue and its sync. Talks to the API through `useApi`; storage rules in `utils/surveys/surveyDb.ts`.
 */
export function useSurveyCollect() {
  const api = useApi();
  const charity = useCharity();
  const me = useCurrentUser();
  wire();

  async function ready(): Promise<SurveyCollector | null> {
    const charityId = charity.current.value?.id;
    const userId = (await me.ensure())?.id;
    if (!charityId || !userId) return null;
    const key = `${userId}:${charityId}`;
    let collector = collectors.get(key);
    if (!collector) {
      collector = createSurveyCollector(httpApi(api, charityId), { userId, charityId });
      collectors.set(key, collector);
    }
    current.value = collector;
    return collector;
  }

  const unsent = computed(() => current.value?.entries.value.length ?? 0);
  return { collector: current, ready, unsent };
}
