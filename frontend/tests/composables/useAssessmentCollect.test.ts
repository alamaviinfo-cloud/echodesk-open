import "fake-indexeddb/auto";
import { IDBFactory } from "fake-indexeddb";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { useAssessmentCollect } from "~/composables/useAssessmentCollect";
import { setSharedDevice } from "~/utils/deviceStorage";
import { runLocalSignOut } from "~/utils/signOutHooks";
import { wipeSurveyDbs } from "~/utils/surveys/surveyDb";

function stub(shared: boolean) {
  const api = {
    get: vi.fn(async (url: string) => {
      if (url.endsWith("/assessments/device")) return { device: { shared } };
      if (url.endsWith("/assessment-rounds")) return [{ id: "r-1", name: "Deneme", code_prefix: "HHA", status: "open" }];
      throw new Error(`unexpected ${url}`);
    }),
    post: vi.fn(async () => ({ results: [] })),
    resolveError: (err: unknown) => String(err),
  };
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
  // The surveys module is off: the queue must not depend on it.
  g.useModules = () => ({ hasModule: (key: string) => key !== "surveys" });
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

describe("useAssessmentCollect", () => {
  it("asks the assessments module whether the device is shared and stores on a personal device", async () => {
    const api = stub(false);
    const collector = await useAssessmentCollect().ready();
    await collector!.refresh();
    expect(api.get).toHaveBeenCalledWith("/charities/c-1/assessments/device");
    expect(api.get).not.toHaveBeenCalledWith("/charities/c-1/surveys/mine");
    expect(collector!.persistent.value).toBe(true);
  });

  it("keeps the queue in memory when the server says the device is shared", async () => {
    stub(true);
    const collector = await useAssessmentCollect().ready();
    await collector!.refresh();
    expect(collector!.persistent.value).toBe(false);
  });
});
