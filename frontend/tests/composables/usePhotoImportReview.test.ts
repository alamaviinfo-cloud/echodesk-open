import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { effectScope, ref } from "vue";
import { flushPromises } from "@vue/test-utils";
import { usePhotoImportReview } from "~/composables/usePhotoImportReview";
import { makeDraft, makeField, makeGroup } from "../utils/photoImportFixtures";

const api = {
  get: vi.fn(), put: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn(), upload: vi.fn(),
  resolveError: (err: unknown) => String((err as { detail?: unknown } | null)?.detail ?? "error"),
};
const BASE = "/charities/c-1/orphans/photo-import/drafts/d-1";

function start() {
  const scope = effectScope();
  const review = scope.run(() => usePhotoImportReview("d-1"))!;
  return { scope, review };
}

beforeEach(() => {
  Object.values(api).forEach((fn) => typeof fn === "function" && "mockReset" in fn && fn.mockReset());
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
});
afterEach(() => vi.useRealTimers());

describe("usePhotoImportReview", () => {
  it("edits a working copy, saves every group (new ones without an id) and adopts the server's answer", async () => {
    api.get.mockResolvedValueOnce(makeDraft());
    const { scope, review } = start();
    await review.load();
    expect(review.pending.value).toBe(1);
    expect(review.block.value).toBe("unsure");

    review.confirm("g-1", "first_name");
    expect(review.pending.value).toBe(0);
    expect(review.dirty.value).toBe(true);
    review.setValue("g-2", "first_name", "Derin");
    review.removeGroup("g-2");
    const added = review.addGroup("child");
    review.addField(added, { key: "first_name", type: "text", choices: null, sensitive: false });
    review.setValue(added, "first_name", "Yeni");

    api.patch.mockResolvedValueOnce(makeDraft({ unsure_left: 0, groups: [makeGroup({ fields: [makeField({ unsure: true, confirmed: true })] })] }));
    expect(await review.save()).toBe(true);
    const body = api.patch.mock.calls[0]![1] as { groups: { id: string | null; fields: { key: string; value: string; confirmed: boolean }[] }[] };
    expect(api.patch.mock.calls[0]![0]).toBe(BASE);
    expect(body.groups.map((group) => group.id)).toEqual(["g-1", null]);
    expect(body.groups[0]!.fields[0]).toEqual({ key: "first_name", value: "Deniz", confirmed: true });
    expect(body.groups[1]!.fields).toEqual([{ key: "first_name", value: "Yeni", confirmed: true }]);
    expect(review.dirty.value).toBe(false);
    expect(review.block.value).toBeNull();
    scope.stop();
  });

  it("saves unsaved edits before approving, then approves with the duplicate choice (lists only)", async () => {
    api.get.mockResolvedValueOnce(makeDraft());
    const { scope, review } = start();
    await review.load();
    review.clear("g-1", "first_name");
    api.patch.mockResolvedValueOnce(makeDraft({ groups: [makeGroup({ fields: [makeField({ unsure: true, value: "", edited: true, confirmed: true })] })] }));
    api.post.mockResolvedValueOnce({
      draft: makeDraft({ status: "approved", groups: [] }),
      result: { kind: "orphan_import", import_id: "i-1", created: 1, skipped: 0, failed: 0, rows: [{ row: 1, result: "created", name: "Deniz Örnek" }] },
    });
    expect(await review.approve("create")).toBe(true);
    expect(api.patch).toHaveBeenCalledTimes(1);
    expect(api.post).toHaveBeenCalledWith(`${BASE}/approve`, { on_duplicate: "create" });
    expect(review.draft.value?.status).toBe("approved");
    expect(review.approved.value?.rows).toHaveLength(1);
    scope.stop();
  });

  it("does not approve while the server's fresh check still has errors, and reloads after a refused approval", async () => {
    api.get.mockResolvedValueOnce(makeDraft({ groups: [makeGroup()] }));
    const { scope, review } = start();
    await review.load();
    review.setValue("g-1", "first_name", "Derin");
    api.patch.mockResolvedValueOnce(makeDraft({ groups: [makeGroup({ validation: { errors: [{ field: "date_of_birth", code: "invalid_date" }], warnings: [] } })] }));
    expect(await review.approve()).toBe(false);
    expect(api.post).not.toHaveBeenCalled();
    expect(review.block.value).toBe("errors");

    api.get.mockResolvedValueOnce(makeDraft({ mode: "form", groups: [makeGroup({ kind: "household" })] }));
    await review.load();
    api.post.mockRejectedValueOnce({ detail: "error.photo_import.unsure_left", status: 409 });
    api.get.mockResolvedValueOnce(makeDraft({ mode: "form", groups: [makeGroup({ kind: "household", fields: [makeField({ unsure: true })] })] }));
    expect(await review.approve("create")).toBe(false);
    // A form sends no duplicate choice.
    expect(api.post).toHaveBeenCalledWith(`${BASE}/approve`, {});
    expect(review.actionError.value).toBe("error.photo_import.unsure_left");
    expect(review.pending.value).toBe(1);
    scope.stop();
  });

  it("opens the step-up when the server asks for it and runs the same request after it", async () => {
    api.get.mockRejectedValueOnce({ detail: "error.orphans.step_up_required", status: 403 }).mockResolvedValueOnce(makeDraft({ mode: "document" }));
    const { scope, review } = start();
    const loading = review.load();
    await flushPromises();
    expect(review.stepUp.open.value).toBe(true);
    review.stepUp.verified();
    await loading;
    await flushPromises();
    expect(review.draft.value?.mode).toBe("document");

    // Cancelled on a fresh open: nothing is shown.
    const other = start();
    api.get.mockRejectedValueOnce({ detail: "error.orphans.step_up_required", status: 403 });
    const pendingLoad = other.review.load();
    await flushPromises();
    other.review.stepUp.cancel();
    await pendingLoad;
    expect(other.review.locked.value).toBe(true);
    expect(other.review.draft.value).toBeNull();
    scope.stop();
    other.scope.stop();
  });

  it("asks again while the draft is queued or read, keeps unsaved work on a background refresh, and stops when disposed", async () => {
    vi.useFakeTimers();
    api.get.mockResolvedValueOnce(makeDraft({ status: "reading", groups: [] }));
    const { scope, review } = start();
    await review.load();
    api.get.mockResolvedValueOnce(makeDraft());
    await vi.advanceTimersByTimeAsync(4000);
    expect(api.get).toHaveBeenCalledTimes(2);
    expect(review.draft.value?.status).toBe("ready");

    review.setValue("g-1", "first_name", "Derin");
    api.get.mockResolvedValueOnce(makeDraft({ pages: [] }));
    await review.load(true);
    expect(review.groups.value[0]!.fields[0]!.value).toBe("Derin");
    expect(review.draft.value?.pages).toEqual([]);

    api.get.mockResolvedValueOnce(makeDraft({ status: "queued", groups: [] }));
    review.dirty.value = false;
    await review.load(true);
    scope.stop();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(api.get).toHaveBeenCalledTimes(4);
  });

  it("deletes the draft and forgets it; a 404 says the draft is not there", async () => {
    api.get.mockResolvedValueOnce(makeDraft());
    const { scope, review } = start();
    await review.load();
    api.delete.mockResolvedValueOnce(undefined);
    expect(await review.remove()).toBe(true);
    expect(review.draft.value).toBeNull();

    api.get.mockRejectedValueOnce({ detail: "error.photo_import.draft_not_found", status: 404 });
    await review.load();
    expect(review.notFound.value).toBe(true);
    scope.stop();
  });
});
