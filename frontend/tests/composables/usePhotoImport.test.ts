import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { usePhotoImport } from "~/composables/usePhotoImport";

const api = { get: vi.fn(), put: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn(), upload: vi.fn(), resolveError: vi.fn() };
const BASE = "/charities/c-1/orphans/photo-import";

beforeEach(() => {
  Object.values(api).forEach((fn) => fn.mockReset());
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
});
afterEach(() => vi.restoreAllMocks());

describe("usePhotoImport", () => {
  it("talks to the contract's routes under the organization's orphans", async () => {
    const client = usePhotoImport();
    await client.status();
    await client.setEnabled(true);
    await client.drafts();
    await client.drafts({ status: "ready", mode: "list" });
    await client.get("d-1");
    await client.save("d-1", [{ id: "g-1", kind: "child", fields: [{ key: "first_name", value: "Deniz", confirmed: true }] }]);
    await client.approve("d-1", "create");
    await client.approve("d-2");
    await client.reject("d-1");
    await client.retry("d-1");
    await client.remove("d-1");
    await client.accessLog(50);
    await client.accessLog(50, 41);
    expect(api.get.mock.calls.map((call) => call[0])).toEqual([
      `${BASE}/status`, `${BASE}/drafts`, `${BASE}/drafts?status=ready&mode=list`, `${BASE}/drafts/d-1`, `${BASE}/access-log?limit=50`,
      `${BASE}/access-log?limit=50&before_id=41`,
    ]);
    expect(api.put).toHaveBeenCalledWith(`${BASE}/settings`, { enabled: true });
    expect(api.patch).toHaveBeenCalledWith(`${BASE}/drafts/d-1`, { groups: [{ id: "g-1", kind: "child", fields: [{ key: "first_name", value: "Deniz", confirmed: true }] }] });
    expect(api.post.mock.calls).toEqual([
      [`${BASE}/drafts/d-1/approve`, { on_duplicate: "create" }],
      [`${BASE}/drafts/d-2/approve`, {}],
      [`${BASE}/drafts/d-1/reject`, {}],
      [`${BASE}/drafts/d-1/retry`, {}],
    ]);
    expect(api.delete).toHaveBeenCalledWith(`${BASE}/drafts/d-1`);
  });

  it("uploads multipart with the mode, the draft split and the target, and never a file's own name", async () => {
    const client = usePhotoImport();
    const files = [new File(["a"], "Deniz Örnek ön.jpg", { type: "image/jpeg" }), new File(["b"], "arka.png", { type: "image/png" }), new File(["c"], "liste.pdf", { type: "application/pdf" })];
    const progress = vi.fn();
    await client.upload({ mode: "form", files, groups: [[0, 1], [2]], round_id: "r-1" }, progress);
    const [path, form, onProgress] = api.upload.mock.calls[0]!;
    expect(path).toBe(`${BASE}/uploads`);
    expect(onProgress).toBe(progress);
    const body = form as FormData;
    expect(body.get("mode")).toBe("form");
    expect(body.get("groups")).toBe("[[0,1],[2]]");
    expect(body.get("round_id")).toBe("r-1");
    expect(body.has("orphan_id")).toBe(false);
    expect((body.getAll("files") as File[]).map((file) => file.name)).toEqual(["page-1.jpg", "page-2.png", "page-3.pdf"]);

    await client.upload({ mode: "document", files: [files[0]!], orphan_id: "o-1", doc_type: "death_certificate" });
    const doc = api.upload.mock.calls[1]![1] as FormData;
    expect([doc.get("orphan_id"), doc.get("doc_type"), doc.has("groups"), doc.has("round_id")]).toEqual(["o-1", "death_certificate", false, false]);
  });
});
