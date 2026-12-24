import "fake-indexeddb/auto";
import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { useOrphanVisitCollect } from "~/composables/useOrphanVisitCollect";
import { setSharedDevice } from "~/utils/deviceStorage";
import { runLocalSignOut } from "~/utils/signOutHooks";
import { openSurveyDb, surveyDbExists, wipeSurveyDbs } from "~/utils/surveys/surveyDb";
import { buildVisitItem, emptyVisitForm, orphanVisitDbName, queuedVisit } from "~/utils/orphanVisits";

// One invented file of mine (full view) and the server's answers.
const FILE = { id: "o-1", file_number: "YT-000007", full_name: "Deniz Örnek", next_visit_date: "2027-01-10", status: "active", city: "Örnekşehir" };

function stub(options: { shared?: boolean | "refused"; visit?: (url: string) => Promise<unknown> } = {}) {
  const api = {
    get: vi.fn(async (url: string): Promise<unknown> => {
      if (url.endsWith("/assessments/device")) {
        if (options.shared === "refused") throw { status: 403, detail: "error.auth.permission_denied" };
        return { device: { shared: options.shared ?? false } };
      }
      if (url.startsWith("/charities/c-1/orphans?")) return { items: [FILE], total: 1, page: 1 };
      throw new Error(`unexpected ${url}`);
    }),
    post: vi.fn(async (url: string) => (options.visit ? options.visit(url) : { id: "v-1" })),
    resolveError: (err: unknown) => String(err),
  };
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
  g.useCurrentUser = () => ({ ensure: async () => ({ id: "u-1" }) });
  return api;
}

const entry = () => {
  const item = buildVisitItem({ ...emptyVisitForm("2026-12-01", "o-1"), child_seen: "yes" });
  return queuedVisit(item, { household_label: "YT-000007", round_name: "orphans.visits.kinds.presence" });
};

beforeEach(() => {
  (globalThis as { indexedDB: IDBFactory }).indexedDB = new IDBFactory();
  setSharedDevice(null);
});
afterEach(async () => {
  runLocalSignOut();
  await wipeSurveyDbs();
});

describe("useOrphanVisitCollect", () => {
  it("shows my files' number, name, next visit and status, stores them on a personal device without the name", async () => {
    const api = stub();
    const collector = (await useOrphanVisitCollect().ready())!;
    await collector.refresh();
    const listUrl = api.get.mock.calls.map(([url]) => url as string).find((url) => url.startsWith("/charities/c-1/orphans?"))!;
    expect(listUrl).toContain("worker=me");
    expect(collector.list.value).toEqual([{ id: "o-1", file_number: "YT-000007", full_name: "Deniz Örnek", next_visit_date: "2027-01-10", status: "active" }]);
    expect(collector.persistent.value).toBe(true);
    expect(await surveyDbExists(orphanVisitDbName("u-1", "c-1"))).toBe(true);
    // The device copy keeps no child's name: an offline reload (a new tab, the list request failing) shows numbers only.
    const stored = await (await openSurveyDb(orphanVisitDbName("u-1", "c-1"))).getAll("surveys");
    expect(stored).toEqual([{ id: "o-1", file_number: "YT-000007", full_name: "", next_visit_date: "2027-01-10", status: "active" }]);
    runLocalSignOut();
    api.get.mockImplementation(async () => { throw new TypeError("Failed to fetch"); });
    const offline = (await useOrphanVisitCollect().ready())!;
    await offline.refresh();
    expect(offline.fromCache.value).toBe(true);
    expect(offline.list.value.map((f) => f.full_name)).toEqual([""]);
  });

  it("sends a queued visit with its client_uuid and leaves the device empty", async () => {
    const api = stub();
    const collector = (await useOrphanVisitCollect().ready())!;
    await collector.refresh();
    const queued = entry();
    await collector.enqueue(queued);
    await collector.sync();
    expect(api.post).toHaveBeenCalledWith("/charities/c-1/orphans/o-1/visits", expect.objectContaining({ client_uuid: queued.client_uuid, child_seen: true }));
    expect(collector.entries.value).toEqual([]);
  });

  it("keeps a visit the server cannot take now, and marks a refused one failed with its code", async () => {
    let answer: "down" | "refused" = "down";
    stub({ visit: async () => { throw answer === "down" ? { status: 503, detail: "errors.unavailable" } : { status: 409, detail: "error.orphans.file_closed" }; } });
    const collector = (await useOrphanVisitCollect().ready())!;
    await collector.refresh();
    await collector.enqueue(entry());
    await collector.sync();
    expect(collector.pending.value).toHaveLength(1);
    collector.dispose();
    answer = "refused";
    await collector.sync(true);
    expect(collector.failed.value.map((e) => e.error)).toEqual(["error.orphans.file_closed"]);
  });

  it("offers a file opened from its page only when this person may record a visit on it, and keeps it off the device", async () => {
    const api = stub();
    const other = { ...FILE, id: "o-2", file_number: "YT-000008", full_name: "Ece Örnek" };
    const answers: Record<string, unknown> = {
      "/charities/c-1/orphans/o-2": { ...other, can: { edit: true } },
      "/charities/c-1/orphans/o-3": { ...other, id: "o-3", can: { edit: false } },
      "/charities/c-1/orphans/o-4": { ...other, id: "o-4", status: "exited", can: { edit: true } },
    };
    const list = api.get.getMockImplementation()!;
    api.get.mockImplementation(async (url: string) => (url in answers ? answers[url] : list(url)));
    const visits = useOrphanVisitCollect();
    const collector = (await visits.ready())!;
    await collector.refresh();
    expect(await visits.fileFor("o-2")).toEqual({ id: "o-2", file_number: "YT-000008", full_name: "Ece Örnek", next_visit_date: "2027-01-10", status: "active" });
    for (const id of ["o-3", "o-4", "o-6"]) expect(await visits.fileFor(id), id).toBeNull();
    expect(collector.list.value.map((f) => f.id)).toEqual(["o-1"]);
    const stored = await (await openSurveyDb(orphanVisitDbName("u-1", "c-1"))).getAll("surveys");
    expect(stored.map((f: { id: string }) => f.id)).toEqual(["o-1"]);
  });

  it("keeps nothing on a shared device, and stays in memory when the device answer is refused", async () => {
    stub({ shared: true });
    const shared = (await useOrphanVisitCollect().ready())!;
    await shared.refresh();
    expect(shared.persistent.value).toBe(false);
    expect(await surveyDbExists(orphanVisitDbName("u-1", "c-1"))).toBe(false);
    runLocalSignOut();

    stub({ shared: "refused" });
    const unknown = (await useOrphanVisitCollect().ready())!;
    await unknown.refresh();
    expect(unknown.persistent.value).toBe(false);
  });
});
