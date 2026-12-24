import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { useOrphans } from "~/composables/useOrphans";

const api = {
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
  upload: vi.fn(),
  download: vi.fn(),
  resolveError: () => "boom",
};

beforeEach(() => {
  for (const fn of Object.values(api)) if (typeof fn === "function" && "mockReset" in fn) fn.mockReset();
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
});

const form = (call: unknown[]) => Object.fromEntries((call[1] as FormData).entries());

describe("useOrphans", () => {
  it("lists with the filters as a query string, and reads one file", async () => {
    api.get.mockResolvedValue({ items: [], total: 0, page: 1 });
    const orphans = useOrphans();
    await orphans.list({ status: ["active", "suspended"], worker: "me", page: 2 });
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans?status=active&status=suspended&worker=me&page=2", undefined);
    await orphans.list({});
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans", undefined);
    await orphans.get("o-1");
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1");
  });

  it("uses a given organization over the current one", async () => {
    api.get.mockResolvedValue({});
    await useOrphans(() => "c-9").settings();
    expect(api.get).toHaveBeenCalledWith("/charities/c-9/orphans/settings");
  });

  it("writes files, status and the duplicate check", async () => {
    api.post.mockResolvedValue({ candidates: [{ beneficiary_id: "b-1" }] });
    const orphans = useOrphans();
    await orphans.create({ household_id: "h-1", child: { first_name: "Deniz" }, duplicates_confirmed: true });
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans", { household_id: "h-1", child: { first_name: "Deniz" }, duplicates_confirmed: true });
    expect(await orphans.duplicateCheck({ first_name: "Deniz", household_id: "h-1" })).toEqual([{ beneficiary_id: "b-1" }]);
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/duplicate-check", { first_name: "Deniz", household_id: "h-1" });
    await orphans.update("o-1", { grade: "4", care_change_reason: "moved" });
    expect(api.patch).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1", { grade: "4", care_change_reason: "moved" });
    await orphans.setStatus("o-1", { status: "suspended", reason: "unreachable", note: "" });
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/status", { status: "suspended", reason: "unreachable", note: "" });
    await orphans.remove("o-1");
    expect(api.delete).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1");
  });

  it("opens identity and health with POST and handles the step-up", async () => {
    const orphans = useOrphans();
    await orphans.openIdentity("o-1");
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/identity");
    await orphans.openHealth("o-1");
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/health");
    await orphans.stepUpStatus();
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/step-up");
    await orphans.stepUp({ code: "123456" });
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/step-up", { code: "123456" });
    await orphans.lockStepUp();
    expect(api.delete).toHaveBeenLastCalledWith("/charities/c-1/orphans/step-up");
  });

  it("documents: checklist, update, multipart upload, file removal, open", async () => {
    const orphans = useOrphans();
    const pdf = new File(["x"], "olum.pdf", { type: "application/pdf" });
    await orphans.documents("o-1");
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/documents");
    await orphans.updateDocument("o-1", "death_certificate", { verified: true });
    expect(api.put).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/documents/death_certificate", { verified: true });
    await orphans.uploadDocument("o-1", "death_certificate", pdf);
    expect(api.upload.mock.calls[0]![0]).toBe("/charities/c-1/orphans/o-1/documents/death_certificate/file");
    expect(form(api.upload.mock.calls[0]!).file).toBeInstanceOf(File);
    await orphans.removeDocumentFile("o-1", "death_certificate");
    expect(api.delete).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/documents/death_certificate/file");
    await orphans.openDocument("o-1", "report_card");
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/documents/report_card/open");
  });

  it("images and consents", async () => {
    const orphans = useOrphans();
    const image = new File(["x"], "eller.jpg", { type: "image/jpeg" });
    await orphans.uploadMedia("o-1", { file: image, kind: "hands", captured_on: "2026-11-01", consent_id: null, note: "" });
    const [path] = api.upload.mock.calls[0]!;
    expect(path).toBe("/charities/c-1/orphans/o-1/media");
    expect(Object.keys(form(api.upload.mock.calls[0]!)).sort()).toEqual(["captured_on", "file", "kind"]);
    await orphans.updateMedia("o-1", "m-1", { approved: true });
    expect(api.patch).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/media/m-1", { approved: true });
    await orphans.deleteMedia("o-1", "m-1");
    expect(api.delete).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/media/m-1");
    await orphans.addConsent("o-1", { purpose: "registration", given_by_type: "custodial_parent", method: "signature", given_on: "2026-11-01" });
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/consents", expect.objectContaining({ purpose: "registration" }));
    await orphans.withdrawConsent("o-1", "k-1", "Aile istedi");
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/consents/k-1/withdraw", { reason: "Aile istedi" });
  });

  it("organization-wide reads, the access log and the export address", async () => {
    const orphans = useOrphans();
    await orphans.openItems();
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/open-items");
    await orphans.missingDocuments();
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/missing-documents");
    await orphans.accessLog({ orphanId: "o-1", limit: 50 });
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/access-log?orphan_id=o-1&limit=50");
    await orphans.saveSettings({ file_prefix: "YT", clear_fiqh_age_limit: true });
    expect(api.put).toHaveBeenLastCalledWith("/charities/c-1/orphans/settings", { file_prefix: "YT", clear_fiqh_age_limit: true });
    await orphans.history("o-1");
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/o-1/history");
    expect(orphans.exportUrl()).toBe("/charities/c-1/orphans/export.xlsx");
    await orphans.exportXlsx({ includeIdentity: true, reason: "Denetim" });
    expect(api.download).toHaveBeenLastCalledWith("/charities/c-1/orphans/export.xlsx?include_identity=true&reason=Denetim");
  });

  it("table import: template, preview and commit as multipart, batches and rollback", async () => {
    const orphans = useOrphans();
    const sheet = new File(["x"], "liste.xlsx");
    await orphans.importTemplate();
    expect(api.download).toHaveBeenLastCalledWith("/charities/c-1/orphans/import/template.xlsx", "child-files-import-template.xlsx");
    await orphans.importPreview(sheet);
    expect(Object.keys(form(api.upload.mock.calls[0]!))).toEqual(["file", "options"]);
    await orphans.importCommit(sheet, ["first_name", null], { dry_run: true, on_duplicate: "skip", on_existing: "skip" });
    const [path, ] = api.upload.mock.calls[1]!;
    const sent = form(api.upload.mock.calls[1]!);
    expect(path).toBe("/charities/c-1/orphans/import/commit");
    expect(sent.mapping).toBe('["first_name",null]');
    expect(sent.options).toBe('{"dry_run":true,"on_duplicate":"skip","on_existing":"skip"}');
    await orphans.importBatches();
    expect(api.get).toHaveBeenLastCalledWith("/charities/c-1/orphans/imports");
    await orphans.rollbackImport("i-1");
    expect(api.post).toHaveBeenLastCalledWith("/charities/c-1/orphans/imports/i-1/rollback");
  });

  it("offers active staff as responsible workers, by user id", async () => {
    api.get.mockResolvedValue([
      { id: "m-1", user_id: "u-1", user_name: "Selin", status: "active" },
      { id: "m-3", user_id: "u-3", user_name: "Eski", status: "removed" },
    ]);
    expect(await useOrphans().staff()).toEqual([{ id: "u-1", name: "Selin" }]);
    expect(api.get).toHaveBeenCalledWith("/charities/c-1/members");
  });

  it("finds households and their members for the create flow", async () => {
    api.get.mockResolvedValueOnce({ count: 1, results: [{ id: "h-1" }] }).mockResolvedValueOnce({ id: "h-1", members: [{ id: "b-1" }] });
    const orphans = useOrphans();
    expect(await orphans.households(" Yıldız ")).toEqual([{ id: "h-1" }]);
    expect(api.get).toHaveBeenNthCalledWith(1, "/charities/c-1/households?limit=20&q=Y%C4%B1ld%C4%B1z");
    expect(await orphans.householdMembers("h-1")).toEqual([{ id: "b-1" }]);
    expect(api.get).toHaveBeenNthCalledWith(2, "/charities/c-1/households/h-1");
  });
});
