import { beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import ReviewPage from "~/pages/orphans/photo-import/[id].vue";
import { orphanComponents, orphanStubs, stubOrphanNuxt, type OrphanNuxt } from "../utils/orphanScreenFixtures";
import { makeDraft, makeField, makeGroup, photoImportStubs } from "../utils/photoImportFixtures";

const BASE = "/charities/c-1/orphans/photo-import/drafts/d-1";
const global = { stubs: { ...orphanStubs, ...photoImportStubs }, components: orphanComponents };
let nuxt: OrphanNuxt & { api: OrphanNuxt["api"] & { patch: ReturnType<typeof vi.fn>; delete: ReturnType<typeof vi.fn> } };
const push = vi.fn();

async function mountPage(draft = makeDraft()) {
  nuxt.api.get.mockResolvedValueOnce(draft);
  const wrapper = mount(ReviewPage, { global });
  await flushPromises();
  return wrapper;
}

beforeEach(() => {
  const base = stubOrphanNuxt(["orphans.import"]);
  nuxt = { ...base, api: Object.assign(base.api, { patch: vi.fn(), delete: vi.fn() }) };
  push.mockReset();
  const g = globalThis as Record<string, unknown>;
  g.useRoute = () => ({ path: "/orphans/photo-import/d-1", params: { id: "d-1" }, query: {} });
  g.useRouter = () => ({ push, replace: vi.fn() });
  g.useUnsavedGuard = () => {};
});

describe("photo import review page", () => {
  it("keeps 'Onayla' closed, with the reason, until every 'emin değilim' value is confirmed", async () => {
    const wrapper = await mountPage();
    expect(nuxt.api.get).toHaveBeenCalledWith(BASE);
    expect(wrapper.find("[data-testid=photo-import-status-rule]").text()).toBe("photoImport.notes.candidates");
    const field = wrapper.find("[data-testid=photo-import-group-g-1] [data-testid=photo-import-field-first_name]");
    expect(field.find("[data-testid=photo-import-unsure]").exists()).toBe(true);
    expect(wrapper.find("[data-testid=photo-import-approve]").attributes("disabled")).toBeDefined();
    expect(wrapper.find("[data-testid=photo-import-approve-reason]").text()).toBe('photoImport.review.block.unsure:{"n":1}');

    await field.find("[data-testid=photo-import-confirm]").trigger("click");
    // A confirmed value folds into one line with its done mark.
    const folded = wrapper.find("[data-testid=photo-import-group-g-1] [data-testid=photo-import-field-first_name]");
    expect(folded.attributes("data-folded")).toBeDefined();
    expect(folded.find("[data-testid=photo-import-resolved]").exists()).toBe(true);
    expect(wrapper.find("[data-testid=photo-import-approve]").attributes("disabled")).toBeUndefined();
    expect(wrapper.find("[data-testid=photo-import-approve]").text()).toContain("photoImport.cam.saveApprove");
    expect(wrapper.find("[data-testid=photo-import-approve-reason]").exists()).toBe(false);
  });

  it("saves, then approves through the importer, and shows what it wrote with the way to undo it", async () => {
    const wrapper = await mountPage();
    await wrapper.find("[data-testid=photo-import-group-g-1] [data-testid=photo-import-confirm]").trigger("click");
    nuxt.api.patch.mockResolvedValueOnce(makeDraft({ unsure_left: 0, groups: [makeGroup({ fields: [makeField({ unsure: true, confirmed: true })] })] }));
    nuxt.api.post.mockResolvedValueOnce({
      draft: makeDraft({ status: "approved", groups: [], expires_at: null }),
      result: { kind: "orphan_import", import_id: "i-1", created: 1, skipped: 0, failed: 0, rows: [{ row: 1, result: "created", name: "Deniz Örnek", file_number: "YT-2026-0042" }] },
    });
    await wrapper.find("[data-testid=photo-import-approve]").trigger("click");
    await wrapper.find("[data-testid=photo-import-cam-confirm-yes]").trigger("click");
    await flushPromises();
    expect(nuxt.api.patch.mock.calls[0]![0]).toBe(BASE);
    expect(nuxt.api.post).toHaveBeenCalledWith(`${BASE}/approve`, { on_duplicate: "skip" });
    expect(nuxt.toast.success).toHaveBeenCalledWith("photoImport.review.approved");
    expect(wrapper.find("[data-testid=photo-import-result-rows]").text()).toContain("YT-2026-0042");
    expect(wrapper.find("[data-testid=photo-import-result-link]").attributes("href")).toBe("/orphans/import");
    expect(wrapper.find("[data-testid=photo-import-review-bar]").exists()).toBe(false);
  });

  it("frames the selected field's region on its page, or the whole page when the model gave no box", async () => {
    const wrapper = await mountPage();
    expect(wrapper.find("[data-testid=photo-import-region]").exists()).toBe(false);
    await wrapper.find("[data-testid=photo-import-group-g-1] [data-testid=photo-import-field-first_name] [data-testid=photo-import-show]").trigger("click");
    expect(wrapper.find("[data-testid=photo-import-region]").attributes("style")).toContain("left: 10.00%");
    await wrapper.find("[data-testid=photo-import-field-father_status] [data-testid=photo-import-show]").trigger("click");
    expect(wrapper.find("[data-testid=photo-import-page-image]").attributes("src")).toBe("https://files.test/p2.jpg");
    expect(wrapper.find("[data-testid=photo-import-whole-page]").exists()).toBe(true);
    await wrapper.find("[data-testid=photo-import-group-g-2] [data-testid=photo-import-show]").trigger("click");
    expect(wrapper.find("[data-testid=photo-import-unknown-page]").exists()).toBe(true);
  });

  it("shows read values as plain text, never as HTML, and keeps hidden values out of sight", async () => {
    const draft = makeDraft({
      groups: [makeGroup({ fields: [makeField({ value: "<img src=x onerror=alert(1)>" }), makeField({ key: "id_number", value: "", hidden: true, sensitive: true })] })],
      schema: { child: [{ key: "first_name", type: "text", choices: null, sensitive: false }, { key: "id_number", type: "text", choices: null, sensitive: true }] },
    });
    const wrapper = await mountPage(draft);
    expect(wrapper.find("[data-testid=photo-import-group-g-1] img").exists()).toBe(false);
    expect((wrapper.find("[data-testid=photo-import-field-first_name] input").element as HTMLInputElement).value).toBe("<img src=x onerror=alert(1)>");
    const hidden = wrapper.find("[data-testid=photo-import-field-id_number]");
    expect(hidden.find("[data-testid=photo-import-hidden]").text()).toBe("photoImport.field.hidden");
    expect(hidden.find("input").exists()).toBe(false);
  });

  it("words the importer's messages, a possible duplicate in the same list, and blocks approval on errors", async () => {
    const draft = makeDraft({
      groups: [
        makeGroup({ validation: { errors: [{ field: "first_name", code: "required" }, { field: "_row", code: "household_missing" }], warnings: [] } }),
        makeGroup({ id: "g-2", validation: { errors: [], warnings: [], duplicate: { source: "file", by: ["name"], group_id: "g-1" } } }),
      ],
    });
    const wrapper = await mountPage(draft);
    expect(wrapper.find("[data-testid=photo-import-group-g-1]").text()).toContain("orphans.import.issues.household_missing");
    expect(wrapper.find("[data-testid=photo-import-group-g-1] [data-testid=photo-import-field-first_name]").text()).toContain("orphans.import.issues.required");
    expect(wrapper.find("[data-testid=photo-import-duplicate-text]").text()).toBe('photoImport.group.duplicateInList:{"n":1,"by":"orphans.import.duplicateBy.name"}');
    expect(wrapper.find("[data-testid=orphan-import-options]").exists()).toBe(true);
    expect(wrapper.find("[data-testid=photo-import-approve-reason]").text()).toBe("photoImport.review.block.errors");
  });

  it("asks before deleting and goes back to the list; a failed draft offers retry", async () => {
    const wrapper = await mountPage(makeDraft({ status: "failed", groups: [], error_code: "error.photo_import.read_failed" }));
    expect(wrapper.find("[data-testid=photo-import-failed]").text()).toContain("error.photo_import.read_failed");
    nuxt.api.post.mockResolvedValueOnce(makeDraft({ status: "queued", groups: [] }));
    await wrapper.find("[data-testid=photo-import-retry]").trigger("click");
    await flushPromises();
    expect(nuxt.api.post).toHaveBeenCalledWith(`${BASE}/retry`, {});
    expect(wrapper.find("[data-testid=photo-import-reading]").exists()).toBe(true);

    nuxt.api.delete.mockResolvedValueOnce(undefined);
    await wrapper.find("[data-testid=photo-import-delete]").trigger("click");
    await flushPromises();
    expect(nuxt.confirm).toHaveBeenCalledWith(expect.objectContaining({ danger: true }));
    expect(nuxt.api.delete).toHaveBeenCalledWith(BASE);
    expect(push).toHaveBeenCalledWith("/orphans/photo-import");
    wrapper.unmount();
  });
});
