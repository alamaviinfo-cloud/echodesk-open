import { beforeEach, describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import PhotoImportDraftNotes from "~/components/photoImport/PhotoImportDraftNotes.vue";
import PhotoImportFieldInput from "~/components/photoImport/PhotoImportFieldInput.vue";
import PhotoImportFieldRow from "~/components/photoImport/PhotoImportFieldRow.vue";
import PhotoImportPageViewer from "~/components/photoImport/PhotoImportPageViewer.vue";
import PhotoImportResult from "~/components/photoImport/PhotoImportResult.vue";
import PhotoImportCamReviewBar from "~/components/photoImport/cam/PhotoImportCamReviewBar.vue";
import { orphanComponents, orphanStubs, stubOrphanNuxt } from "../utils/orphanScreenFixtures";
import { makeDraft, makeField, photoImportStubs } from "../utils/photoImportFixtures";

const global = { stubs: { ...orphanStubs, ...photoImportStubs }, components: orphanComponents };

beforeEach(() => {
  stubOrphanNuxt([]);
});

describe("PhotoImportFieldInput", () => {
  it("offers the choices in words and keeps a value that fits none as 'Okunan' until another is picked", async () => {
    const wrapper = mount(PhotoImportFieldInput, {
      props: { kind: "child", spec: { key: "father_status", type: "choice", choices: ["alive", "deceased"], sensitive: false }, value: "vefat etmiş" },
      global,
    });
    expect(wrapper.findAll("option").map((option) => option.text())).toEqual([
      "photoImport.field.empty", 'photoImport.field.asRead:{"value":"vefat etmiş"}', "orphans.parentStatus.alive", "orphans.parentStatus.deceased",
    ]);
    await wrapper.find("select").setValue("deceased");
    expect(wrapper.emitted("update:value")).toEqual([["deceased"]]);
  });

  it("shows a read yes/no as Evet/Hayır and joins a multi choice with commas", async () => {
    const yesNo = mount(PhotoImportFieldInput, { props: { kind: "household", spec: { key: "consent_given", type: "bool", choices: null, sensitive: false }, value: "true" }, global });
    expect((yesNo.find("select").element as HTMLSelectElement).value).toBe("evet");
    const multi = mount(PhotoImportFieldInput, {
      props: { kind: "household", spec: { key: "languages", type: "multi", choices: ["tr", "fa", "ar"], sensitive: false }, value: "tr, fa" },
      global,
    });
    const boxes = multi.findAll("input[type=checkbox]");
    expect(boxes.map((box) => (box.element as HTMLInputElement).checked)).toEqual([true, true, false]);
    await boxes[2]!.setValue(true);
    expect(multi.emitted("update:value")!.at(-1)).toEqual(["tr, fa, ar"]);
  });
});

describe("PhotoImportFieldRow", () => {
  it("folds a value once the person has confirmed it, although the server asks for that until the draft is saved", async () => {
    const errors = [{ code: "unsure_unconfirmed" }] as any;
    const props = { mode: "form" as const, kind: "household" as const, spec: null, errors, warnings: [], selected: false };
    const wrapper = mount(PhotoImportFieldRow, { props: { ...props, field: makeField({ unsure: true, confirmed: false }) }, global });
    expect(wrapper.find("[data-folded]").exists()).toBe(false);
    await wrapper.setProps({ field: makeField({ unsure: true, confirmed: true }) });
    expect(wrapper.find("[data-folded]").exists()).toBe(true);
    await wrapper.setProps({ errors: [{ code: "value_too_long" }] as any });
    expect(wrapper.find("[data-folded]").exists()).toBe(false);
  });

  it("says in a sentence that a field could not be read, takes 'leave empty' for it, and stays open while it is filled in", async () => {
    const errors = [{ field: "first_name", code: "unsure_unconfirmed" }] as any;
    const unread = makeField({ value: "", unsure: true });
    const wrapper = mount(PhotoImportFieldRow, { props: { mode: "form", kind: "household", spec: null, errors, warnings: [], selected: false, field: unread }, global });
    expect(wrapper.get("[data-testid=photo-import-unread]").text()).toBe("photoImport.field.unread");
    expect(wrapper.text()).not.toContain("photoImport.issues.unsure_unconfirmed");
    expect(wrapper.get("[data-testid=photo-import-confirm]").text()).toBe("photoImport.field.leaveEmpty");
    await wrapper.get("[data-testid=photo-import-confirm]").trigger("click");
    expect(wrapper.emitted("confirm")).toHaveLength(1);
    await wrapper.get("input").setValue("D");
    expect(wrapper.emitted("update:value")).toEqual([["D"]]);
    await wrapper.setProps({ field: { ...unread, value: "D", edited: true, confirmed: true } });
    expect([wrapper.find("input").exists(), wrapper.find("[data-testid=photo-import-unread]").exists()]).toEqual([true, false]);
  });
});

describe("PhotoImportFieldRow for a field the viewer may not see", () => {
  const row = (unread: boolean) => mount(PhotoImportFieldRow, {
    props: { mode: "form", kind: "household", spec: null, errors: [], warnings: [], selected: false, field: makeField({ value: "", unsure: true, hidden: true, unread }) }, global,
  });

  it("offers only to leave it empty when it could not be read", async () => {
    const wrapper = row(true);
    expect(wrapper.get("[data-testid=photo-import-unread]").text()).toBe("photoImport.field.unreadHidden");
    expect(wrapper.find("input").exists()).toBe(false);
    await wrapper.get("[data-testid=photo-import-confirm]").trigger("click");
    expect(wrapper.emitted("confirm")).toHaveLength(1);
    expect(row(false).find("[data-testid=photo-import-confirm]").exists()).toBe(false);
  });
});

describe("PhotoImportPageViewer", () => {
  const pages = makeDraft().pages;

  it("pages through, frames a region in percents and asks for fresh links when a page no longer loads", async () => {
    const wrapper = mount(PhotoImportPageViewer, { props: { pages, focus: null }, global });
    expect(wrapper.find("[data-testid=photo-import-page-number]").text()).toBe('photoImport.viewer.pageOf:{"n":1,"total":2}');
    await wrapper.find("[data-testid=photo-import-next]").trigger("click");
    expect(wrapper.find("img").attributes("src")).toBe("https://files.test/p2.jpg");
    await wrapper.setProps({ focus: { page: 1, box: [0.25, 0.5, 0.75, 0.6] } });
    expect(wrapper.find("img").attributes("src")).toBe("https://files.test/p1.jpg");
    expect(wrapper.find("[data-testid=photo-import-region]").attributes("style")).toBe("left: 25.00%; top: 50.00%; width: 50.00%; height: 10.00%;");
    await wrapper.find("img").trigger("error");
    expect(wrapper.emitted("expired")).toHaveLength(1);
  });

  it("frames the whole page for a box that is missing or makes no sense", async () => {
    const wrapper = mount(PhotoImportPageViewer, { props: { pages, focus: { page: 2, box: [0.9, 0.9, 0.1, 0.1] } }, global });
    expect(wrapper.find("[data-testid=photo-import-region]").exists()).toBe(false);
    expect(wrapper.find("[data-testid=photo-import-whole-page]").exists()).toBe(true);
  });
});

describe("PhotoImportCamReviewBar", () => {
  it("writes why 'Onayla' is closed and offers only what the status allows", () => {
    const ready = mount(PhotoImportCamReviewBar, { props: { status: "ready", dirty: false, block: "unsure", pending: 3, busy: "", message: "" }, global });
    expect(ready.find("[data-testid=photo-import-approve]").attributes("disabled")).toBeDefined();
    expect(ready.find("[data-testid=photo-import-approve-reason]").text()).toBe('photoImport.review.block.unsure:{"n":3}');
    expect(ready.find("[data-testid=photo-import-retry]").exists()).toBe(false);
    const rejected = mount(PhotoImportCamReviewBar, { props: { status: "rejected", dirty: false, block: null, pending: 0, busy: "", message: "" }, global });
    expect(rejected.find("[data-testid=photo-import-approve]").exists()).toBe(false);
    expect(rejected.find("[data-testid=photo-import-reject]").exists()).toBe(false);
    expect(rejected.find("[data-testid=photo-import-delete]").exists()).toBe(true);
  });
});

describe("PhotoImportResult", () => {
  it("words a form's household rows with the same result words as a list's", () => {
    const rows = [{ ref: "FOTO-1", head_name: "Fatma Deneme", result: "created", code: "HHA-001" }];
    const wrapper = mount(PhotoImportResult, {
      props: { result: { kind: "assessment_import", import_id: "i-1", created: 1, skipped: 0, failed: 0, rows } },
      global,
    });
    // The result word comes from its own key, never the raw code (the stub's `t` returns the key).
    const parts = wrapper.findAll("[data-testid=photo-import-result-rows] li span").map((span) => span.text());
    expect(parts).toEqual(["Fatma Deneme", "photoImport.result.rowResults.created", "HHA-001"]);
  });
});

describe("PhotoImportDraftNotes", () => {
  it("says a mismatched page once, and as an error that the file's document cannot be replaced with it (N3)", () => {
    const draft = makeDraft({
      mode: "document",
      doc_type: "death_certificate",
      matches_type: false,
      status_rule: null,
      validation: {
        errors: [{ field: "", code: "doc_type_mismatch" }],
        warnings: [{ field: "", code: "doc_type_mismatch" }, { field: "", code: "replaces_document" }],
      },
    });
    const wrapper = mount(PhotoImportDraftNotes, { props: { draft }, global });
    expect(wrapper.find("[data-testid=photo-import-mismatch]").text()).toBe("photoImport.issues.doc_type_mismatch");
    expect(wrapper.findAll("li").map((item) => item.text())).toEqual([
      "photoImport.notes.mismatchCannotReplace", 'photoImport.issues.replaces_document:{"code":"replaces_document"}',
    ]);
    expect(wrapper.text().split("photoImport.issues.doc_type_mismatch")).toHaveLength(2);
  });
});
