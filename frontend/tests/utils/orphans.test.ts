import { beforeEach, describe, expect, it } from "vitest";
import {
  PARENT_STATUSES, assentBand, assentHolds, assentWarningFor, careDiff, changeFieldKey, changeValueText, classAccepted,
  classWords, filtersFromModel, needsStepUp, orphanClass, orphanClasses, orphanListQuery, readSavedViews, removeView, savableFilters,
  fileWorkers, saveView, statusFamily,
} from "~/utils/orphans";

describe("orphanClass mirrors the backend's classify.orphan_class", () => {
  // The backend's table (apps/orphans/classify.py): the father's side decides first.
  it.each([
    ["deceased", "deceased", "double"],
    ["deceased", "alive", "paternal"],
    ["deceased", "missing", "paternal"],
    ["missing", "detained", "both_missing"],
    ["detained", "missing", "both_missing"],
    ["missing", "alive", "father_missing"],
    ["detained", "deceased", "father_missing"],
    ["alive", "deceased", "maternal"],
    ["unknown", "deceased", "maternal"],
    ["abandoned", "deceased", "maternal"],
    ["abandoned", "alive", "abandoned"],
    ["alive", "missing", "none"],
    ["alive", "alive", "none"],
    ["unknown", "unknown", "none"],
  ])("father %s, mother %s → %s", (father, mother, expected) => {
    expect(orphanClass(father, mother)).toBe(expected);
  });

  it("gives a class for every pair of the six statuses", () => {
    for (const father of PARENT_STATUSES) for (const mother of PARENT_STATUSES) expect(orphanClass(father, mother)).toBeTruthy();
  });

  it("an empty setting accepts all six; a child in no group is never accepted", () => {
    expect(classAccepted(["maternal"], [])).toBe(true);
    expect(classAccepted(["maternal"], ["paternal"])).toBe(false);
    expect(classAccepted([], [])).toBe(false);
    // Unknown settings values are ignored, as on the server.
    expect(classAccepted(["maternal"], ["bogus"])).toBe(true);
  });
});

describe("orphanClasses mirrors the backend's classify.matching_classes", () => {
  it.each([
    ["deceased", "deceased", ["paternal", "double"]],
    ["deceased", "alive", ["paternal"]],
    ["deceased", "missing", ["paternal"]],
    ["missing", "detained", ["father_missing", "both_missing"]],
    ["missing", "deceased", ["maternal", "father_missing"]],
    ["detained", "alive", ["father_missing"]],
    ["alive", "deceased", ["maternal"]],
    ["abandoned", "deceased", ["maternal", "abandoned"]],
    ["abandoned", "alive", ["abandoned"]],
    ["alive", "missing", []],
    ["unknown", "unknown", []],
  ])("father %s, mother %s → %j", (father, mother, expected) => {
    expect(orphanClasses(father, mother)).toEqual(expected);
  });

  it("always holds the one label, and nothing for a child in no group", () => {
    for (const father of PARENT_STATUSES) {
      for (const mother of PARENT_STATUSES) {
        const label = orphanClass(father, mother);
        const groups = orphanClasses(father, mother);
        expect(label === "none" ? groups : groups.includes(label as never), `${father}/${mother}`).toEqual(label === "none" ? [] : true);
      }
    }
  });

  it("accepts a double orphan where only paternal orphans are taken in", () => {
    expect(classAccepted(orphanClasses("deceased", "deceased"), ["paternal"])).toBe(true);
  });

  it("words the label first, then the other groups", () => {
    const t = (key: string, params?: Record<string, unknown>) => (params ? `${key}:${JSON.stringify(params)}` : key);
    expect(classWords(t, "double", ["paternal", "double"])).toBe('orphans.classes.double (orphans.summary.alsoIn:{"classes":"orphans.classes.paternal"})');
    expect(classWords(t, "maternal", ["maternal"])).toBe("orphans.classes.maternal");
    // An older answer without `classes` still reads.
    expect(classWords(t, "none", undefined)).toBe("orphans.classes.none");
  });
});

describe("the child's say on a consent (backend ASSENT_BANDS, consent_in_force, assent_warning)", () => {
  it("finds the age band on the consent day", () => {
    expect(assentBand("2014-06-15", "2026-06-14")).toBe("7_11");
    expect(assentBand("2014-06-15", "2026-06-15")).toBe("12_plus");
    expect(assentBand("2020-01-01", "2026-12-01")).toBe("under_7");
    expect(assentBand(null, "2026-12-01")).toBe("");
    expect(assentBand("2014-06-15", "")).toBe("");
  });

  it("warns about an unknown or estimated birth date", () => {
    expect(assentWarningFor({ date: null, estimated: false })).toBe("age_unknown");
    expect(assentWarningFor({ date: "2016-03-14", estimated: true })).toBe("age_estimated");
    expect(assentWarningFor({ date: "2016-03-14", estimated: false })).toBe("");
  });

  it("lets a consent hold unless the child refused, and from 12 only with the child's assent", () => {
    expect(assentHolds("under_7", "not_asked")).toBe(true);
    expect(assentHolds("", "refused")).toBe(false);
    expect(assentHolds("7_11", "refused")).toBe(false);
    expect(assentHolds("12_plus", "informed")).toBe(false);
    expect(assentHolds("12_plus", "given")).toBe(true);
    expect(assentHolds("", "not_asked")).toBe(true);
  });
});

describe("list filters", () => {
  it("turn the URL model into API filters, dropping unknown values", () => {
    const filters = filtersFromModel({
      q: "  Umut 10 ", status: ["active", "bogus"], orphan_class: "paternal", age_min: "6", age_max: "x", gender: "female",
      worker: "me", missing_documents: "1", community: " Hillside ",
    });
    expect(filters).toEqual({
      q: "Umut 10", status: ["active"], orphan_class: ["paternal"], age_min: 6, gender: "female", worker: "me",
      missing_documents: true, community: "Hillside",
    });
    expect(orphanListQuery({ ...filters, page: 2 })).toBe(
      "q=Umut+10&status=active&orphan_class=paternal&gender=female&age_min=6&community=Hillside&worker=me&missing_documents=true&page=2",
    );
  });

  it("a worker filter is me, none or a user id", () => {
    expect(filtersFromModel({ worker: "x; drop" }).worker).toBeUndefined();
    expect(filtersFromModel({ worker: "0b8f1e2a-8c1d-4c55-9a39-4a3f3b1c2d4e" }).worker).toBe("0b8f1e2a-8c1d-4c55-9a39-4a3f3b1c2d4e");
  });
});

describe("saved views", () => {
  beforeEach(() => localStorage.clear());

  it("keep filters only, never the search text", () => {
    expect(savableFilters({ q: "Ayşe", status: ["active"], gender: "", age_min: "6" })).toEqual({ status: ["active"], age_min: "6" });
    const views = saveView("c-1", " Bekleyenler ", { q: "Ayşe", gender: "male" });
    expect(views).toEqual([{ name: "Bekleyenler", filters: { gender: "male" } }]);
    expect(localStorage.getItem("orphans:views:c-1")).not.toContain("Ayşe");
    expect(readSavedViews("c-1")).toEqual(views);
    expect(readSavedViews("c-2")).toEqual([]);
  });

  it("replace a view of the same name and remove one", () => {
    saveView("c-1", "A", { status: "active" });
    saveView("c-1", "B", { gender: "male" });
    saveView("c-1", "A", { status: "suspended" });
    expect(readSavedViews("c-1").map((v) => [v.name, v.filters.status ?? null])).toEqual([["A", "suspended"], ["B", null]]);
    expect(removeView("c-1", "A").map((v) => v.name)).toEqual(["B"]);
  });

  it("survive broken storage", () => {
    localStorage.setItem("orphans:views:c-1", "{not json");
    expect(readSavedViews("c-1")).toEqual([]);
    localStorage.setItem("orphans:views:c-1", JSON.stringify([{ name: 1 }, { name: "ok", filters: { q: "x", status: "active" } }]));
    expect(readSavedViews("c-1")).toEqual([{ name: "ok", filters: { status: "active" } }]);
  });
});

describe("the file's books", () => {
  const t = (key: string) => key;

  it("name each field, hidden ones by their group", () => {
    expect(changeFieldKey("father_status")).toBe("orphans.fields.father_status");
    expect(changeFieldKey("child.date_of_birth")).toBe("orphans.fields.child_date_of_birth");
    expect(changeFieldKey("identity.id_number")).toBe("orphans.identity.fields.id_number");
    expect(changeFieldKey("health.functioning")).toBe("orphans.health.fields.functioning");
    expect(changeFieldKey("document.report_card")).toBe("orphans.docTypes.report_card");
    expect(changeFieldKey("media.hands")).toBe("orphans.mediaKinds.hands");
    expect(changeFieldKey("consent.image_use")).toBe("orphans.consentPurposes.image_use");
    expect(changeFieldKey("visit.intake")).toBe("orphans.visits.kinds.intake");
    expect(changeFieldKey("task.urgent_wellbeing")).toBe("orphans.tasks.kinds.urgent_wellbeing");
    expect(changeFieldKey("goal.education")).toBe("orphans.goals.areas.education");
    expect(changeFieldKey("wellbeing")).toBe("orphans.fields.wellbeing");
    expect(changeFieldKey("waiting_since")).toBe("orphans.fields.waiting_since");
  });

  it("word coded values and leave free text as it is", () => {
    expect(changeValueText("father_status", "missing", t)).toBe("orphans.parentStatus.missing");
    expect(changeValueText("orphan_class", "none", t)).toBe("orphans.classes.none");
    expect(changeValueText("attends_school", true, t)).toBe("common.yes");
    expect(changeValueText("caregiver_name", "", t)).toBe("—");
    expect(changeValueText("languages", ["tr", "ar"], t)).toBe("tr, ar");
    expect(changeValueText("consent.registration", "withdrawn", t)).toBe("orphans.history.consentEvents.withdrawn");
    expect(changeValueText("grade", "4", t)).toBe("4");
    expect(changeValueText("visit.intake", "done", t)).toBe("orphans.visits.outcomes.done");
    expect(changeValueText("task.reassessment", "cancelled", t)).toBe("orphans.tasks.status.cancelled");
    expect(changeValueText("goal.health", "achieved", t)).toBe("orphans.goals.statuses.achieved");
    expect(changeValueText("wellbeing", "recorded", t)).toBe("orphans.history.consentEvents.recorded");
  });

  it("lists the care fields that changed", () => {
    expect(careDiff({ lives_with: "mother", caregiver_name: "A" }, { lives_with: "grandparent", caregiver_name: "A" })).toEqual(["lives_with"]);
  });
});

describe("codes and families", () => {
  it("maps statuses to families", () => {
    expect(statusFamily("suspended")).toBe("problem");
    expect(statusFamily("active")).toBe("active");
  });

  it("spots the step-up refusal", () => {
    expect(needsStepUp({ detail: "error.orphans.step_up_required", status: 403 })).toBe(true);
    expect(needsStepUp({ detail: "error.orphans.forbidden", status: 403 })).toBe(false);
    expect(needsStepUp(null)).toBe(false);
  });
});

describe("fileWorkers", () => {
  // Invented colleagues and roles.
  const ROLES = [
    { id: "r-field", permissions: ["orphans.program", "orphans.edit_assigned"] },
    { id: "r-team", permissions: ["orphans.program", "orphans.edit"] },
    { id: "r-reader", permissions: ["orphans.program"] },
    { id: "r-edit-only", permissions: ["orphans.edit_assigned"] },
  ];
  const member = (user_id: string, extra: Record<string, unknown> = {}) => ({ user_id, user_name: `Kişi ${user_id}`, status: "active", ...extra });
  const MEMBERS = [
    member("owner", { is_owner: true }),
    member("field", { role_ids: ["r-field"] }),
    member("team", { role_ids: ["r-team"] }),
    member("reader", { role_ids: ["r-reader"] }),
    member("split", { role_ids: ["r-reader", "r-edit-only"] }),
    member("gone", { role_ids: ["r-team"], status: "suspended" }),
  ];

  it("lists only active staff who may edit a file: owners, programme + edit or edit_assigned (from any of their roles)", () => {
    expect(fileWorkers(MEMBERS, ROLES).map((p) => p.id)).toEqual(["owner", "field", "team", "split"]);
  });

  it("falls back to every active staff member when the roles cannot be read", () => {
    expect(fileWorkers(MEMBERS, null).map((p) => p.id)).toEqual(["owner", "field", "team", "reader", "split"]);
  });
});
