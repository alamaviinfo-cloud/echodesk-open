import { describe, expect, it } from "vitest";
import {
  approveBlock, boolChoice, boxStyle, choiceLabelKey, fieldLabelKey, fieldPending, fieldUnread, groupLevelIssues, issueKey, joinMulti, oversized, pageName,
  pendingFields, splitMulti, toPatchGroups, uploadGroups, withValue,
} from "~/utils/photoImport";
import { makeField, makeGroup } from "./photoImportFixtures";

describe("the 'emin değilim' gate", () => {
  it("holds a field that could not be read until it is filled in or left empty; a blank one is no question", () => {
    const unread = makeField({ unsure: true, value: "" });
    expect([fieldPending(unread), fieldUnread(unread)]).toEqual([true, true]);
    expect(approveBlock({ groups: [makeGroup({ fields: [unread] })], draftErrors: [], dirty: false, busy: false })).toBe("unsure");
    for (const done of [withValue(unread, "North"), { ...unread, confirmed: true }]) expect([fieldPending(done), fieldUnread(done)]).toEqual([false, false]);
    expect(fieldPending(makeField({ value: "" }))).toBe(false);
    expect(fieldUnread(makeField({ unsure: true }))).toBe(false);
  });

  it("lets a field that could not be read be left empty by whoever may not see it, and sends only that", () => {
    const unread = makeField({ unsure: true, value: "", hidden: true, unread: true });
    const state = (field: typeof unread) => ({ groups: [makeGroup({ fields: [field] })], draftErrors: [], dirty: false, busy: false });
    expect([fieldUnread(unread), approveBlock(state(unread))]).toEqual([true, "unsure"]);
    expect(toPatchGroups(state(unread).groups)[0]!.fields).toEqual([]);
    const left = { ...unread, confirmed: true };
    expect(approveBlock(state(left))).toBeNull();
    expect(toPatchGroups(state(left).groups)[0]!.fields).toEqual([{ key: "first_name", value: "", confirmed: true }]);
    // One that holds a value stays closed and is never sent.
    expect(toPatchGroups([makeGroup({ fields: [{ ...left, unread: false }] })])[0]!.fields).toEqual([]);
  });

  it("holds an unsure value until it is confirmed, corrected or cleared", () => {
    expect(fieldPending(makeField({ unsure: true }))).toBe(true);
    expect(fieldPending(makeField({ unsure: true, confirmed: true }))).toBe(false);
    expect(fieldPending(makeField({ unsure: true, edited: true }))).toBe(false);
    expect(fieldPending(makeField({ unsure: true, value: "", confirmed: true }))).toBe(false); // left empty
    expect(fieldPending(makeField())).toBe(false);
    // A value the viewer may no longer see cannot be confirmed here: it keeps the gate closed.
    expect(fieldPending(makeField({ unsure: true, hidden: true, value: "" }))).toBe(true);
  });

  it("closes 'Onayla' with the first reason that holds", () => {
    const unsure = makeGroup({ fields: [makeField({ unsure: true })] });
    const withError = makeGroup({ validation: { errors: [{ field: "date_of_birth", code: "invalid_date" }], warnings: [] } });
    expect(approveBlock({ groups: [], draftErrors: [], dirty: false, busy: false })).toBe("empty");
    expect(approveBlock({ groups: [unsure], draftErrors: [], dirty: false, busy: false })).toBe("unsure");
    expect(approveBlock({ groups: [makeGroup({ fields: [makeField({ unsure: true, hidden: true, value: "" })] })], draftErrors: [], dirty: false, busy: false })).toBe("hidden");
    expect(approveBlock({ groups: [withError], draftErrors: [], dirty: false, busy: false })).toBe("errors");
    expect(approveBlock({ groups: [makeGroup()], draftErrors: [{ field: "", code: "too_many_rows" }], dirty: false, busy: false })).toBe("errors");
    // Unsaved edits are saved (and checked again) before approving: old errors do not close it.
    expect(approveBlock({ groups: [withError], draftErrors: [], dirty: true, busy: false })).toBeNull();
    expect(approveBlock({ groups: [makeGroup()], draftErrors: [], dirty: false, busy: true })).toBe("busy");
    expect(approveBlock({ groups: [makeGroup()], draftErrors: [], dirty: false, busy: false })).toBeNull();
    expect(pendingFields([unsure, makeGroup()])).toHaveLength(1);
  });

  it("marks a typed value edited and confirmed, as the server will", () => {
    expect(withValue(makeField({ unsure: true }), "Derya")).toMatchObject({ value: "Derya", edited: true, confirmed: true });
    expect(withValue(makeField({ unsure: true }), "Deniz")).toMatchObject({ edited: false, confirmed: true });
  });
});

describe("the PATCH body", () => {
  it("sends every group, new ones without an id, and never a hidden field", () => {
    const groups = [
      makeGroup({ fields: [makeField({ confirmed: true }), makeField({ key: "id_number", value: "", hidden: true, sensitive: true })] }),
      makeGroup({ id: "new-1", fields: [makeField({ key: "last_name", value: "Örnek", edited: true, confirmed: true })] }),
    ];
    expect(toPatchGroups(groups, new Set(["new-1"]))).toEqual([
      { id: "g-1", kind: "child", fields: [{ key: "first_name", value: "Deniz", confirmed: true }] },
      { id: null, kind: "child", fields: [{ key: "last_name", value: "Örnek", confirmed: true }] },
    ]);
  });
});

describe("words", () => {
  it("borrows field labels and choices from the importer of each mode", () => {
    expect(fieldLabelKey("child", "father_status")).toBe("orphans.import.fields.father_status");
    expect(fieldLabelKey("household", "housing_type")).toBe("assessments.fields.housing_type");
    expect(fieldLabelKey("member", "member_name")).toBe("assessments.import.fields.member_name");
    expect(fieldLabelKey("document", "date_of_death")).toBe("photoImport.fields.date_of_death");
    expect(fieldLabelKey("document", "anything")).toBeNull();
    expect(choiceLabelKey("child", "father_status", "deceased")).toBe("orphans.parentStatus.deceased");
    expect(choiceLabelKey("household", "housing_type", "rent")).toBe("assessments.choices.housing_type.rent");
    expect(choiceLabelKey("member", "member_relation", "child")).toBe("assessments.choices.member_relation.child");
    expect(choiceLabelKey("document", "parent", "father")).toBe("photoImport.parents.father");
    expect(choiceLabelKey("child", "first_name", "Deniz")).toBeNull();
  });

  it("words issue codes with this package's words first, then the mode's importer, else a general one", () => {
    expect(issueKey("list", "unsure_unconfirmed")).toBe("photoImport.issues.unsure_unconfirmed");
    expect(issueKey("list", "existing_child")).toBe("orphans.import.issues.existing_child");
    // The written household code is in the records
    expect(issueKey("list", "existing_household")).toBe("photoImport.issues.existing_household");
    expect(issueKey("form", "head_required")).toBe("assessments.import.codes.head_required");
    expect(issueKey("form", "made_up")).toBe("photoImport.issues.unknown");
    expect(issueKey("document", "made_up")).toBe("photoImport.issues.unknown");
  });

  it("lists a group's issues that name none of its fields at the group", () => {
    const group = makeGroup({ validation: { errors: [{ field: "first_name", code: "required" }, { field: "_row", code: "household_missing" }], warnings: [] } });
    expect(groupLevelIssues(group, "errors")).toEqual([{ field: "_row", code: "household_missing" }]);
  });
});

describe("value shapes", () => {
  it("reads lists comma separated and yes/no as words", () => {
    expect(splitMulti("tr, fa;ar\n")).toEqual(["tr", "fa", "ar"]);
    expect(joinMulti(["tr", "fa"])).toBe("tr, fa");
    expect(boolChoice("Evet")).toBe("yes");
    expect(boolChoice("HAYIR")).toBe("no");
    expect(boolChoice("belki")).toBe("");
  });
});

describe("the page highlight", () => {
  it("turns a sane box into percents and anything else into the whole page", () => {
    expect(boxStyle([0.1, 0.2, 0.3, 0.25])).toEqual({ left: "10.00%", top: "20.00%", width: "20.00%", height: "5.00%" });
    expect(boxStyle([-1, 0, 2, 1])).toEqual({ left: "0.00%", top: "0.00%", width: "100.00%", height: "100.00%" });
    expect(boxStyle(null)).toBeNull();
    expect(boxStyle([0.5, 0.5, 0.4, 0.6])).toBeNull();
    expect(boxStyle([0.1, 0.1, Number.NaN, 0.2])).toBeNull();
    expect(boxStyle(["1", 0, 1, 1] as unknown as [number, number, number, number])).toBeNull();
  });
});

describe("an upload", () => {
  it("splits files into drafts by their draft number, in the order drafts appear; one draft sends no groups", () => {
    expect(uploadGroups([1, 1, 1])).toBeUndefined();
    expect(uploadGroups([1, 1, 2])).toEqual([[0, 1], [2]]);
    expect(uploadGroups([2, 1, 2])).toEqual([[0, 2], [1]]);
  });

  it("never sends a file's own name, and catches files over the size limit", () => {
    expect(pageName(new File(["x"], "Ayşe Örnek kimlik.HEIC"), 0)).toBe("page-1.heic");
    expect(pageName(new File(["x"], "tarama", { type: "application/pdf" }), 2)).toBe("page-3.pdf");
    expect(pageName(new File(["x"], "foto"), 1)).toBe("page-2.jpg");
    const big = new File([new Uint8Array(2 * 1024 * 1024)], "a.jpg");
    expect(oversized([new File(["x"], "b.jpg"), big], 1)).toEqual([1]);
  });
});
