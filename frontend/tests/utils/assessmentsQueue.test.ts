import "fake-indexeddb/auto";
import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { AssessmentRound, AssessmentSyncItem, AssessmentSyncResult } from "~/types/assessments";
import { setSharedDevice } from "~/utils/deviceStorage";
import { buildPayload, emptyForm } from "~/utils/assessments/form";
import {
  ASSESSMENT_SYNC_BATCH, assessmentDbName, createAssessmentCollector, queuedAssessment,
  type AssessmentCollectApi, type QueuedAssessment,
} from "~/utils/assessments/queue";
import { syncOfflineQueue } from "~/utils/offlineQueue";
import { surveyDbName, wipeSurveyDbs } from "~/utils/surveys/surveyDb";

const IDS = { userId: "u-me", charityId: "c-1" };
const names = async () => (await indexedDB.databases()).map((d) => d.name ?? "").filter(Boolean).sort();
const ROUND = { id: "r-1", name: "HHA 2026", code_prefix: "HHA", status: "active" } as AssessmentRound;
const CLOSED = { id: "r-0", name: "Eski", code_prefix: "ESK", status: "closed" } as AssessmentRound;

function entry(n = 1): QueuedAssessment {
  const state = emptyForm();
  state.round_id = "r-1";
  state.household.new.head_name = `Örnek Hane ${n}`;
  return queuedAssessment(buildPayload(state), { round_name: "HHA · HHA 2026", household_label: `Örnek Hane ${n}` });
}

function fakeApi(opts: { shared?: boolean | null; roundsFail?: boolean } = {}) {
  const sent: AssessmentSyncItem[][] = [];
  const api = {
    sent,
    answer: (item: AssessmentSyncItem): AssessmentSyncResult => ({ client_uuid: item.client_uuid, status: "created", id: `a-${item.client_uuid}`, code: "HHA-001" }),
    syncError: null as unknown,
    rounds: vi.fn(async () => {
      if (opts.roundsFail) throw new TypeError("offline");
      return [ROUND, CLOSED];
    }),
    deviceShared: vi.fn(async () => (opts.shared === undefined ? false : opts.shared)),
    sync: vi.fn(async (items: AssessmentSyncItem[]) => {
      sent.push(items);
      if (api.syncError) throw api.syncError;
      return { results: items.map((i) => api.answer(i)) };
    }),
  };
  return api as typeof api & AssessmentCollectApi;
}

beforeEach(() => {
  (globalThis as { indexedDB: IDBFactory }).indexedDB = new IDBFactory();
  setSharedDevice(null);
});
afterEach(() => vi.useRealTimers());

describe("a queued submission", () => {
  it("carries its own client_uuid in the item and a new one each time", () => {
    const a = entry();
    const b = entry();
    expect(a.item.client_uuid).toBe(a.client_uuid);
    expect(a.client_uuid).not.toBe(b.client_uuid);
    expect(a.item.submitted_at).toBe(a.created_at);
    expect(a.status).toBe("queued");
  });
});

describe("sending the queue (syncOfflineQueue)", () => {
  const hooks = () => {
    const saved: QueuedAssessment[] = [];
    const dropped: string[] = [];
    return { saved, dropped, save: async (e: QueuedAssessment) => void saved.push({ ...e }), drop: async (uuid: string) => void dropped.push(uuid) };
  };

  it("sends at most 20 a request; created and duplicate leave the device, rejected stays failed with its code", async () => {
    const entries = Array.from({ length: 23 }, (_, i) => entry(i));
    const api = fakeApi();
    api.answer = (item) => item.client_uuid === entries[1]!.client_uuid
      ? { client_uuid: item.client_uuid, status: "duplicate", id: "a-old", code: "HHA-002" }
      : item.client_uuid === entries[2]!.client_uuid
        ? { client_uuid: item.client_uuid, status: "rejected", error: "error.assessments.round_closed" }
        : { client_uuid: item.client_uuid, status: "created", id: "a-x", code: "HHA-003" };
    const h = hooks();
    const report = await syncOfflineQueue(entries, api, h, ASSESSMENT_SYNC_BATCH);
    expect(api.sent.map((batch) => batch.length)).toEqual([ASSESSMENT_SYNC_BATCH, 3]);
    expect(report).toEqual({ sent: 22, rejected: 1, transient: false, error: null });
    expect(h.dropped).toHaveLength(22);
    expect(h.saved).toEqual([expect.objectContaining({ client_uuid: entries[2]!.client_uuid, status: "failed", error: "error.assessments.round_closed" })]);
  });

  it.each([[{ status: 0, detail: "errors.network" }], [{ status: 503, detail: "error.generic" }], [{ status: 429, detail: "error.rate" }], [new TypeError("fetch failed")]])(
    "keeps everything queued after %j (tried again later)",
    async (failure) => {
      const entries = [entry(1), entry(2)];
      const api = fakeApi();
      api.syncError = failure;
      const h = hooks();
      const report = await syncOfflineQueue(entries, api, h, ASSESSMENT_SYNC_BATCH);
      expect(report.transient).toBe(true);
      expect(entries.every((e) => e.status === "queued")).toBe(true);
      expect(h.saved).toEqual([]);
      expect(h.dropped).toEqual([]);
    },
  );

  it("marks a batch failed when the server refuses it outright (a lost permission)", async () => {
    const entries = [entry(1)];
    const api = fakeApi();
    api.syncError = { status: 403, detail: "error.auth.permission_denied" };
    const report = await syncOfflineQueue(entries, api, hooks(), ASSESSMENT_SYNC_BATCH);
    expect(report).toMatchObject({ transient: false, rejected: 1, error: "error.auth.permission_denied" });
    expect(entries[0]).toMatchObject({ status: "failed", error: "error.auth.permission_denied" });
  });

  it("keeps an item the server answered 'retry' queued and tries it again with the backoff; the rest go on", async () => {
    const entries = [entry(1), entry(2), entry(3)];
    const api = fakeApi();
    api.answer = (item) => item.client_uuid === entries[1]!.client_uuid
      ? { client_uuid: item.client_uuid, status: "retry", error: "error.uploads.scan_unavailable" }
      : { client_uuid: item.client_uuid, status: "created", id: "a-x", code: "HHA-001" };
    const h = hooks();
    const report = await syncOfflineQueue(entries, api, h, ASSESSMENT_SYNC_BATCH);
    expect(report).toEqual({ sent: 2, rejected: 0, transient: true, error: "error.uploads.scan_unavailable" });
    expect(entries[1]).toMatchObject({ status: "queued", error: null });
    expect(h.dropped).toEqual([entries[0]!.client_uuid, entries[2]!.client_uuid]);
    expect(h.saved).toEqual([]);
  });

  it("never sends a failed entry again by itself", async () => {
    const failed = { ...entry(), status: "failed" as const, error: "error.assessments.invalid" };
    const api = fakeApi();
    await syncOfflineQueue([failed], api, hooks(), ASSESSMENT_SYNC_BATCH);
    expect(api.sync).not.toHaveBeenCalled();
  });
});

describe("the device copy", () => {
  it("is named after the survey database, so the survey wipe and pruning cover it", () => {
    expect(assessmentDbName("u-me", "c-1")).toBe(`${surveyDbName("u-me", "c-1")}:assessments`);
    expect(assessmentDbName("u-me", "c-1").split(":")[1]).toBe("u-me");
  });

  it("stores the open rounds and the queue on a device the server says is not shared, and survives a reload", async () => {
    const api = fakeApi({ shared: false });
    const collector = createAssessmentCollector(api, IDS);
    await collector.refresh();
    expect(collector.persistent.value).toBe(true);
    expect(collector.rounds.value.map((r) => r.id)).toEqual(["r-1"]);
    api.syncError = new TypeError("offline");
    await collector.enqueue(entry());
    await collector.sync();
    collector.dispose();
    expect(await names()).toEqual([assessmentDbName("u-me", "c-1")]);

    const offline = createAssessmentCollector(fakeApi({ roundsFail: true }), IDS);
    await offline.refresh();
    expect(offline.fromCache.value).toBe(true);
    expect(offline.rounds.value.map((r) => r.id)).toEqual(["r-1"]);
    expect(offline.entries.value).toHaveLength(1);
    offline.dispose();
  });

  it("keeps nothing on a shared device (memory only) and when the sharing is not known", async () => {
    const shared = createAssessmentCollector(fakeApi({ shared: true }), IDS);
    await shared.refresh();
    await shared.enqueue(entry());
    expect(shared.persistent.value).toBe(false);
    shared.dispose();
    const unknown = createAssessmentCollector(fakeApi({ shared: null }), IDS);
    await unknown.refresh();
    expect(unknown.persistent.value).toBe(false);
    unknown.dispose();
    expect(await names()).toEqual([]);
  });

  it("is wiped with the survey databases; an involuntary sign-out keeps only unsent submissions", async () => {
    const api = fakeApi({ shared: false });
    api.syncError = new TypeError("offline");
    const collector = createAssessmentCollector(api, IDS);
    await collector.refresh();
    await collector.enqueue(entry());
    await collector.sync();
    await wipeSurveyDbs({ keepUnsent: true });
    expect(await names()).toEqual([assessmentDbName("u-me", "c-1")]);
    expect(collector.persistent.value).toBe(false);
    await wipeSurveyDbs();
    expect(await names()).toEqual([]);
    collector.dispose();
  });

  it("drops what it sent and keeps a refused one for 'Edit' or 'Remove'", async () => {
    const api = fakeApi({ shared: false });
    const collector = createAssessmentCollector(api, IDS);
    await collector.refresh();
    const good = entry(1);
    const bad = entry(2);
    api.answer = (item) => item.client_uuid === bad.client_uuid
      ? { client_uuid: item.client_uuid, status: "rejected", error: "error.assessments.invalid_choice" }
      : { client_uuid: item.client_uuid, status: "created", id: "a-1", code: "HHA-001" };
    await collector.enqueue(good);
    await collector.enqueue(bad);
    await collector.sync(true);
    expect(collector.entries.value.map((e) => [e.client_uuid, e.status, e.error])).toEqual([[bad.client_uuid, "failed", "error.assessments.invalid_choice"]]);
    await collector.remove(bad.client_uuid);
    expect(collector.entries.value).toEqual([]);
    collector.dispose();
  });

  it("sends an item the server could not take just now again later, by itself", async () => {
    vi.useFakeTimers();
    const api = fakeApi({ shared: true });
    let busy = true;
    api.answer = (item) => busy
      ? { client_uuid: item.client_uuid, status: "retry", error: "error.assessments.sync_retry" }
      : { client_uuid: item.client_uuid, status: "created", id: "a-1", code: "HHA-001" };
    const collector = createAssessmentCollector(api, IDS);
    await collector.enqueue(entry());
    await collector.sync();
    expect(collector.pending.value).toHaveLength(1);
    expect(collector.failed.value).toEqual([]);
    busy = false;
    await vi.advanceTimersByTimeAsync(2000);
    expect(api.sync).toHaveBeenCalledTimes(2);
    expect(collector.entries.value).toEqual([]);
    collector.dispose();
  });

  it("tries again with a growing pause after a network failure", async () => {
    vi.useFakeTimers();
    const api = fakeApi({ shared: true });
    api.syncError = new TypeError("offline");
    const collector = createAssessmentCollector(api, IDS);
    await collector.enqueue(entry());
    await collector.sync();
    expect(api.sync).toHaveBeenCalledTimes(1);
    api.syncError = null;
    await vi.advanceTimersByTimeAsync(2000);
    expect(api.sync).toHaveBeenCalledTimes(2);
    expect(collector.entries.value).toEqual([]);
    collector.dispose();
  });
});
