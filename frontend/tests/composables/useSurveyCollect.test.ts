import "fake-indexeddb/auto";
import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { useSurveyCollect } from "~/composables/useSurveyCollect";
import { filterQuery, useSurveysApi } from "~/composables/useSurveysApi";
import { setSharedDevice } from "~/utils/deviceStorage";
import { runLocalSignOut } from "~/utils/signOutHooks";
import { wipeSurveyDbs } from "~/utils/surveys/surveyDb";

function stub() {
  const api = {
    get: vi.fn(async (url: string) => (url.endsWith("/mine") ? { device: { shared: false }, surveys: [] } : {})),
    post: vi.fn(async () => ({ results: [] })),
    put: vi.fn(async () => ({})),
    patch: vi.fn(async () => ({})),
    delete: vi.fn(async () => undefined),
    upload: vi.fn(async () => ({ media_id: "m-1" })),
    download: vi.fn(async () => undefined),
    resolveError: (err: unknown) => String(err),
  };
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
  g.useCurrentUser = () => ({ ensure: async () => ({ id: "u-1" }) });
  return api;
}

beforeEach(() => {
  (globalThis as { indexedDB: IDBFactory }).indexedDB = new IDBFactory();
  setSharedDevice(null);
});
afterEach(async () => {
  runLocalSignOut();
  await wipeSurveyDbs();
});

describe("useSurveyCollect", () => {
  it("keeps one collector per person and organization, asks the organization's /surveys/mine", async () => {
    const api = stub();
    const { ready, collector } = useSurveyCollect();
    const first = await ready();
    expect(first).not.toBeNull();
    expect(collector.value).toBe(first);
    expect(await useSurveyCollect().ready()).toBe(first);
    await first!.refresh();
    expect(api.get).toHaveBeenCalledWith("/charities/c-1/surveys/mine");
  });

  it("forgets every collector (and its memory queue) on sign-out", async () => {
    stub();
    const { ready, collector } = useSurveyCollect();
    const first = await ready();
    runLocalSignOut();
    expect(collector.value).toBeNull();
    expect(await ready()).not.toBe(first);
  });
});

describe("useSurveysApi", () => {
  it("scopes every route to the organization and leaves empty filters out", async () => {
    const api = stub();
    const surveys = useSurveysApi();
    await surveys.results("sv-1", { version: 2, channel: "", date_from: "2026-11-01" });
    expect(api.get).toHaveBeenCalledWith("/charities/c-1/surveys/sv-1/results?version=2&date_from=2026-11-01");
    await surveys.exportFile("sv-1", { collector_id: "u-9" }, "xlsx");
    expect(api.download).toHaveBeenCalledWith("/charities/c-1/surveys/sv-1/export?collector_id=u-9&format=xlsx");
    await surveys.forRecord({ beneficiary_id: "b-1", offset: 0, limit: 20 });
    expect(api.get).toHaveBeenCalledWith("/charities/c-1/survey-responses?beneficiary_id=b-1&offset=0&limit=20");
    expect(filterQuery({})).toBe("");
  });
});
