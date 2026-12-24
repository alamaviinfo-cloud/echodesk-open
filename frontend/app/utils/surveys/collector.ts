import { computed, ref } from "vue";
import type { CollectSurvey, MineOut, ResponseIn, SurveyLang, SurveyMediaValue } from "~/types/surveys";
import { settleWithin } from "~/utils/deviceStorage";
import { mediaOf, serializeAnswers } from "~/utils/surveys/answers";
import { visibleAnswers, type Answers } from "~/utils/surveys/conditions";
import {
  idbSurveyStore, mayStoreSurveys, memorySurveyStore, onSurveyDbsWiped, surveyDbExists, surveyDbName, wipeSurveyDbs,
  type QueuedResponse, type SurveyStore,
} from "~/utils/surveys/surveyDb";
import { backoffDelay, newUuid, syncQueue, type SurveySyncApi } from "~/utils/surveys/sync";

export interface CollectApi extends SurveySyncApi {
  mine(): Promise<MineOut>;
  collect(surveyId: string): Promise<CollectSurvey>;
}

const READ_WAIT_MS = 1500;

/**
 * One person's survey collection in one organization: the surveys I may fill (from the server, or the device
 * copy offline) and the queue of responses not sent yet. Content reaches IndexedDB only through `surveyDb.ts` and
 * only on a device that is not shared; on a shared one the queue lives in this tab's memory (the page guards
 * unloading while it holds anything).
 */
export function createSurveyCollector(api: CollectApi, ids: { userId: string; charityId: string }) {
  const name = surveyDbName(ids.userId, ids.charityId);
  const surveys = ref<CollectSurvey[]>([]);
  const entries = ref<QueuedResponse[]>([]);
  const persistent = ref(false);
  const serverShared = ref<boolean | null>(null);
  const status = ref<"idle" | "loading" | "ready" | "error">("idle");
  /** The list shown comes from the device copy (the server could not be reached). */
  const fromCache = ref(false);
  const syncing = ref(false);
  const lastError = ref<string | null>(null);
  let store: SurveyStore = memorySurveyStore();
  let failures = 0;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let running: Promise<void> | null = null;
  let started: Promise<void> | null = null;

  const pending = computed(() => entries.value.filter((e) => e.status === "queued"));
  const failed = computed(() => entries.value.filter((e) => e.status === "failed"));

  async function switchStore(next: SurveyStore) {
    const keep = entries.value;
    store = next;
    persistent.value = next.persistent;
    for (const entry of keep) await settleWithin(store.put(entry).catch(() => {}), READ_WAIT_MS, undefined);
  }

  /** Reads the device copy (an offline reload keeps working when this person's database exists). */
  function start(): Promise<void> {
    started ??= (async () => {
      if (!mayStoreSurveys(null, await surveyDbExists(name))) return;
      store = idbSurveyStore(name);
      persistent.value = true;
      try {
        entries.value = await settleWithin(store.outbox(), READ_WAIT_MS, []);
        if (!surveys.value.length) surveys.value = await settleWithin(store.surveys(), READ_WAIT_MS, []);
      } catch {
        // An unreadable copy is no copy.
      }
    })();
    return started;
  }

  async function refresh(): Promise<void> {
    await start();
    status.value = surveys.value.length ? "ready" : "loading";
    try {
      const mine = await api.mine();
      serverShared.value = mine.device.shared;
      surveys.value = mine.surveys;
      fromCache.value = false;
      status.value = "ready";
      if (mine.device.shared) {
        // A shared device keeps nothing: every survey database goes, unsent responses stay in memory.
        if (store.persistent) await switchStore(memorySurveyStore());
        await wipeSurveyDbs();
      } else if (mayStoreSurveys(false, false)) {
        if (!store.persistent) await switchStore(idbSurveyStore(name));
        await settleWithin(store.saveSurveys(mine.surveys).catch(() => {}), READ_WAIT_MS, undefined);
      }
    } catch {
      fromCache.value = surveys.value.length > 0;
      status.value = fromCache.value ? "ready" : "error";
    }
  }

  /** A survey to fill: from my list, else asked directly (a manager's preview of a draft). */
  async function find(surveyId: string): Promise<CollectSurvey | null> {
    if (status.value === "idle") await refresh();
    const known = surveys.value.find((s) => s.id === surveyId);
    if (known) return known;
    return api.collect(surveyId);
  }

  /** The device stopped allowing storage ('Shared device' on, a wipe): keep the queue in memory. */
  function toMemory() {
    if (!store.persistent) return;
    store = memorySurveyStore();
    persistent.value = false;
    for (const entry of entries.value) void store.put(entry);
  }

  async function save(entry: QueuedResponse) {
    try {
      await settleWithin(store.put(entry), READ_WAIT_MS, undefined);
    } catch {
      toMemory();
      await store.put(entry);
    }
  }

  async function enqueue(entry: QueuedResponse): Promise<void> {
    entries.value = [...entries.value.filter((e) => e.client_uuid !== entry.client_uuid), entry];
    await save(entry);
    void sync();
  }

  async function remove(clientUuid: string): Promise<void> {
    entries.value = entries.value.filter((e) => e.client_uuid !== clientUuid);
    await settleWithin(store.remove(clientUuid).catch(() => {}), READ_WAIT_MS, undefined);
  }

  function schedule() {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      void sync();
    }, backoffDelay(failures));
  }

  /** Sends what is queued (one run at a time); `now` (the "Send now" button) starts the backoff over. */
  function sync(now = false): Promise<void> {
    if (now) failures = 0;
    running ??= (async () => {
      syncing.value = true;
      try {
        // Another tab may have sent some: the stored queue is the truth.
        if (store.persistent) entries.value = await settleWithin(store.outbox(), READ_WAIT_MS, entries.value);
        const report = await syncQueue(entries.value, api, {
          save: async (entry) => {
            entries.value = entries.value.map((e) => (e.client_uuid === entry.client_uuid ? { ...entry } : e));
            await save(entry);
          },
          drop: remove,
        });
        lastError.value = report.error;
        failures = report.transient ? failures + 1 : 0;
        if (report.transient) schedule();
      } finally {
        syncing.value = false;
        running = null;
      }
    })();
    return running;
  }

  // Every survey database was deleted ('Shared device' on, a sign-out): what is unsent stays in memory.
  const stopWipes = onSurveyDbsWiped(toMemory);

  function dispose() {
    if (timer) clearTimeout(timer);
    timer = null;
    stopWipes();
  }

  return {
    surveys, entries, pending, failed, persistent, serverShared, status, fromCache, syncing, lastError,
    start, refresh, find, enqueue, remove, sync, toMemory, dispose,
  };
}

export type SurveyCollector = ReturnType<typeof createSurveyCollector>;

export interface DraftContext {
  survey: CollectSurvey;
  channel: "internal" | "field";
  language: SurveyLang;
  answers: Answers;
  startedAt: string;
  link?: Pick<ResponseIn, "beneficiary_id" | "household_id" | "location_label">;
}

/** A filled form as a queue entry: hidden answers dropped, photos and signatures as bytes to upload first. */
export async function queuedFrom(draft: DraftContext): Promise<QueuedResponse> {
  const visible = visibleAnswers(draft.survey.version.definition, draft.answers);
  const media = await Promise.all(mediaOf(visible).map(async ([key, value]: [string, SurveyMediaValue]) => ({
    question_key: key,
    client_media_id: value.client_media_id,
    media_id: value.media_id,
    name: value.name,
    type: value.blob.type || "image/jpeg",
    data: await value.blob.arrayBuffer(),
  })));
  const answers = serializeAnswers(visible);
  for (const item of media) delete answers[item.question_key];
  const clientUuid = newUuid();
  return {
    client_uuid: clientUuid,
    survey_id: draft.survey.id,
    survey_title: draft.survey.title,
    default_language: draft.survey.default_language,
    response: {
      client_uuid: clientUuid,
      version_id: draft.survey.version.id,
      channel: draft.channel,
      language: draft.language,
      answers,
      ...draft.link,
      started_at: draft.startedAt,
      submitted_at: new Date().toISOString(),
    },
    media,
    status: "queued",
    error: null,
    question_key: null,
    created_at: new Date().toISOString(),
  };
}

/** A refused entry back in the form ("Edit"): its answers with the photos and signatures it carried. */
export function answersOf(entry: QueuedResponse): Answers {
  const answers: Answers = { ...entry.response.answers };
  for (const media of entry.media) {
    answers[media.question_key] = {
      kind: "media", client_media_id: media.client_media_id, media_id: media.media_id, name: media.name,
      blob: new Blob([media.data], { type: media.type }),
    } satisfies SurveyMediaValue;
  }
  return answers;
}
