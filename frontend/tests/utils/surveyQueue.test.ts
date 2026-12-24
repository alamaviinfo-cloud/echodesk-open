import "fake-indexeddb/auto";
import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CollectSurvey, MineOut, ResponseIn, SyncResult } from "~/types/surveys";
import { setSharedDevice } from "~/utils/deviceStorage";
import { answersOf, createSurveyCollector, queuedFrom, type CollectApi } from "~/utils/surveys/collector";
import { mayStoreSurveys, surveyDbName, wipeSurveyDbs } from "~/utils/surveys/surveyDb";
import { backoffDelay, isTransient, syncQueue } from "~/utils/surveys/sync";
import { normalizeQuestion } from "~/utils/surveys/builder";

const IDS = { userId: "u-me", charityId: "c-1" };
const names = async () => (await indexedDB.databases()).map((d) => d.name ?? "").filter(Boolean).sort();

const SURVEY: CollectSurvey = {
  id: "sv-1", title: { tr: "İhtiyaç analizi" }, description: {}, thank_you: {}, purpose: "needs_assessment", status: "open",
  modes: ["field"], languages: ["tr", "ar"], default_language: "tr",
  version: { id: "v-1", number: 1, definition: { sections: [{ key: "s_1", title: {}, description: {}, show_if: null, questions: [
    normalizeQuestion({ key: "q_people", type: "number", text: { tr: "Kişi sayısı" } }),
    normalizeQuestion({ key: "q_photo", type: "photo", text: { tr: "Fotoğraf" } }),
    normalizeQuestion({ key: "q_note", type: "short_text", text: { tr: "Not" }, show_if: { question: "q_people", op: "gt", value: 5 } }),
  ] }] } },
  anonymous: false, one_response_per_person: false, answered: false, link_beneficiary: true,
  closes_at: null,
};

function fakeApi(opts: { shared?: boolean; mineFails?: boolean } = {}) {
  const sent: (ResponseIn & { survey_id: string })[][] = [];
  const uploads: string[] = [];
  const api = {
    sent, uploads,
    answer: (r: ResponseIn): SyncResult => ({ client_uuid: r.client_uuid, status: "created", response_id: `r-${r.client_uuid}`, error: null, question_key: null }),
    uploadError: null as unknown,
    syncError: null as unknown,
    mine: vi.fn(async (): Promise<MineOut> => {
      if (opts.mineFails) throw new TypeError("offline");
      return { device: { shared: !!opts.shared }, surveys: [SURVEY] };
    }),
    collect: vi.fn(async () => SURVEY),
    uploadMedia: vi.fn(async (_surveyId: string, media: { client_media_id: string }) => {
      uploads.push(media.client_media_id);
      if (api.uploadError) throw api.uploadError;
      return { media_id: `m-${media.client_media_id}` };
    }),
    sync: vi.fn(async (responses: (ResponseIn & { survey_id: string })[]) => {
      sent.push(responses);
      if (api.syncError) throw api.syncError;
      return { results: responses.map((r) => api.answer(r)) };
    }),
  };
  return api as typeof api & CollectApi;
}

async function filled(answers: Record<string, unknown> = { q_people: 3 }) {
  return queuedFrom({ survey: SURVEY, channel: "field", language: "tr", answers, startedAt: "2026-11-10T08:00:00Z", link: { location_label: "North camp" } });
}

beforeEach(() => {
  (globalThis as { indexedDB: IDBFactory }).indexedDB = new IDBFactory();
  setSharedDevice(null);
});
afterEach(async () => {
  await wipeSurveyDbs();
  setSharedDevice(null);
  vi.useRealTimers();
});

describe("where survey content may be stored", () => {
  it("stores only when the server said 'not shared' and 'Shared device' is not on", () => {
    expect(mayStoreSurveys(false, false)).toBe(true);
    expect(mayStoreSurveys(true, true)).toBe(false);
    expect(mayStoreSurveys(null, false)).toBe(false);
    // Offline reload: this person's database exists, so the device was not shared when it was written.
    expect(mayStoreSurveys(null, true)).toBe(true);
    setSharedDevice(true);
    expect(mayStoreSurveys(false, true)).toBe(false);
  });

  it("caches the definitions and keeps the queue in IndexedDB on a device that is not shared", async () => {
    const api = fakeApi();
    api.syncError = new TypeError("offline");
    const collector = createSurveyCollector(api, IDS);
    await collector.refresh();
    expect(collector.persistent.value).toBe(true);
    await collector.enqueue(await filled());
    await vi.waitFor(() => expect(collector.syncing.value).toBe(false));
    expect(await names()).toEqual([surveyDbName("u-me", "c-1")]);

    // A reload in airplane mode: the copy opens the form and still holds the unsent response.
    const offline = createSurveyCollector(fakeApi({ mineFails: true }), IDS);
    await offline.refresh();
    expect(offline.fromCache.value).toBe(true);
    expect(offline.surveys.value.map((s) => s.id)).toEqual(["sv-1"]);
    expect(offline.entries.value).toHaveLength(1);
    collector.dispose();
    offline.dispose();
  });

  it("stores nothing on a shared device: the queue stays in memory", async () => {
    const api = fakeApi({ shared: true });
    api.syncError = new TypeError("offline");
    const collector = createSurveyCollector(api, IDS);
    await collector.refresh();
    await collector.enqueue(await filled());
    await vi.waitFor(() => expect(collector.syncing.value).toBe(false));
    expect(collector.persistent.value).toBe(false);
    expect(collector.entries.value).toHaveLength(1);
    expect(await names()).toEqual([]);
    collector.dispose();
  });

  it("wipes every survey database and nothing else when 'Shared device' turns on and on wipeSurveyDbs", async () => {
    const api = fakeApi();
    api.syncError = new TypeError("offline");
    const collector = createSurveyCollector(api, IDS);
    await collector.refresh();
    await collector.enqueue(await filled());
    await vi.waitFor(() => expect(collector.syncing.value).toBe(false));
    const other = createSurveyCollector(fakeApi(), { userId: "u-me", charityId: "c-2" });
    await other.refresh();
    expect(await names()).toHaveLength(2);

    setSharedDevice(true);
    await vi.waitFor(async () => expect(await names()).toEqual([]));
    // The unsent response is not lost: it stays in this tab's memory.
    await vi.waitFor(() => expect(collector.persistent.value).toBe(false));
    expect(collector.entries.value).toHaveLength(1);
    collector.dispose();
    other.dispose();
  });
});

describe("an involuntary end of the session", () => {
  it("keeps unsent responses (definitions go) and deletes a database without any", async () => {
    const api = fakeApi();
    api.syncError = new TypeError("offline");
    const collector = createSurveyCollector(api, IDS);
    await collector.refresh();
    await collector.enqueue(await filled());
    await vi.waitFor(() => expect(collector.syncing.value).toBe(false));
    const other = createSurveyCollector(fakeApi(), { userId: "u-me", charityId: "c-2" });
    await other.refresh();
    collector.dispose();
    other.dispose();

    await wipeSurveyDbs({ keepUnsent: true });
    expect(await names()).toEqual([surveyDbName(IDS.userId, IDS.charityId)]);
    const { openDB } = await import("idb");
    const database = await openDB(surveyDbName(IDS.userId, IDS.charityId));
    expect(await database.count("outbox")).toBe(1);
    expect(await database.count("surveys")).toBe(0);
    database.close();
  });
});

describe("sending the queue", () => {
  it("drops hidden answers and uploads media first, then sends the response with {media_id}", async () => {
    const photo = { kind: "media", client_media_id: "cm-1", media_id: null, name: "a.jpg", blob: new Blob(["jpg"], { type: "image/jpeg" }) };
    const entry = await filled({ q_people: 3, q_photo: photo, q_note: "hidden" });
    expect(entry.response.answers).toEqual({ q_people: 3 });
    expect(entry.media.map((m) => m.client_media_id)).toEqual(["cm-1"]);
    expect(entry.response.client_uuid).toBe(entry.client_uuid);

    const api = fakeApi();
    const dropped: string[] = [];
    const report = await syncQueue([entry], api, { save: async () => {}, drop: async (uuid) => void dropped.push(uuid) });
    expect(report).toEqual({ sent: 1, rejected: 0, transient: false, error: null });
    expect(api.sent[0]![0]!.answers).toEqual({ q_people: 3, q_photo: { media_id: "m-cm-1" } });
    expect(api.sent[0]![0]!.survey_id).toBe("sv-1");
    expect(dropped).toEqual([entry.client_uuid]);
  });

  it("keeps the same ids across retries (idempotent media and responses)", async () => {
    const photo = { kind: "media", client_media_id: "cm-9", media_id: null, name: "a.jpg", blob: new Blob(["jpg"], { type: "image/jpeg" }) };
    const entry = await filled({ q_people: 1, q_photo: photo });
    const api = fakeApi();
    api.uploadError = { detail: "errors.network", status: 0 };
    const hooks = { save: async () => {}, drop: async () => {} };
    expect((await syncQueue([entry], api, hooks)).transient).toBe(true);
    expect(entry.status).toBe("queued");
    api.uploadError = null;
    api.syncError = { detail: "error.server", status: 503 };
    expect((await syncQueue([entry], api, hooks)).transient).toBe(true);
    api.syncError = null;
    expect((await syncQueue([entry], api, hooks)).sent).toBe(1);
    expect(api.uploads).toEqual(["cm-9", "cm-9"]);
    expect(api.sent.map((batch) => batch[0]!.client_uuid)).toEqual([entry.client_uuid, entry.client_uuid]);
  });

  it("removes created and duplicate answers, keeps a rejected one as failed with its error", async () => {
    const api = fakeApi();
    const [a, b, c] = [await filled(), await filled(), await filled()];
    api.answer = (r) => r.client_uuid === b.client_uuid
      ? { client_uuid: r.client_uuid, status: "rejected", response_id: null, error: "error.surveys.invalid_answer", question_key: "q_people" }
      : { client_uuid: r.client_uuid, status: r.client_uuid === c.client_uuid ? "duplicate" : "created", response_id: "r", error: null, question_key: null };
    api.syncError = new TypeError("offline");
    const collector = createSurveyCollector(api, IDS);
    await collector.refresh();
    for (const entry of [a, b, c]) await collector.enqueue(entry);
    await vi.waitFor(() => expect(collector.syncing.value).toBe(false));
    expect(collector.entries.value).toHaveLength(3);
    api.syncError = null;
    await collector.sync(true);
    expect(collector.entries.value.map((e) => [e.client_uuid, e.status, e.error, e.question_key])).toEqual([
      [b.client_uuid, "failed", "error.surveys.invalid_answer", "q_people"],
    ]);
    // A failed response is not sent again by itself.
    api.sync.mockClear();
    await collector.sync(true);
    expect(api.sync).not.toHaveBeenCalled();
    // "Edit" brings its answers back into the form.
    expect(answersOf(collector.entries.value[0]!)).toEqual({ q_people: 3 });
    collector.dispose();
  });

  it("retries network errors, 5xx and 429 with a backoff from 2 s doubling to 60 s", async () => {
    expect([1, 2, 3, 4, 5, 6, 7].map(backoffDelay)).toEqual([2000, 4000, 8000, 16000, 32000, 60000, 60000]);
    expect(isTransient(new TypeError("fetch failed"))).toBe(true);
    expect(isTransient({ status: 429 })).toBe(true);
    expect(isTransient({ status: 502 })).toBe(true);
    expect(isTransient({ status: 400, detail: "error.uploads.infected" })).toBe(false);

    vi.useFakeTimers();
    const api = fakeApi();
    api.syncError = { status: 500, detail: "errors.generic" };
    const collector = createSurveyCollector(api, IDS);
    collector.entries.value.push(await filled());
    await collector.sync(true);
    expect(collector.entries.value[0]!.status).toBe("queued");
    expect(collector.lastError.value).toBe("errors.generic");
    api.syncError = null;
    await vi.advanceTimersByTimeAsync(2000);
    await vi.waitFor(() => expect(collector.entries.value).toEqual([]));
    collector.dispose();
  });

  it("sends at most 50 responses per request", async () => {
    const api = fakeApi();
    const entries = await Promise.all(Array.from({ length: 51 }, () => filled()));
    const report = await syncQueue(entries, api, { save: async () => {}, drop: async () => {} });
    expect(api.sent.map((batch) => batch.length)).toEqual([50, 1]);
    expect(report.sent).toBe(51);
  });
});
