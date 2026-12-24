import { describe, expect, it, vi } from "vitest";
import {
  buildVisitItem, emptyVisitForm, fileLabel, orphanVisitDbName, storedVisitFile, suggestedKind, visitFileOption, visitFormErrors,
  visitFormFromItem, visitKeysFor, visitSyncAdapter, wellbeingShown, type VisitFormState,
} from "~/utils/orphanVisits";
import { surveyDbName } from "~/utils/surveys/surveyDb";
import type { OrphanRow } from "~/types/orphans";

const TODAY = "2026-12-02";
const form = (overrides: Partial<VisitFormState> = {}): VisitFormState => ({ ...emptyVisitForm(TODAY, "o-1"), ...overrides });
const WELLBEING = { nutrition: 3, shelter_care: 4, protection: 4, health: 2, psychosocial: 3, education: 1 };

describe("the visit form", () => {
  it("needs a child, a past date, and a reason (with words for 'other') when the visit was not made", () => {
    expect(visitFormErrors(form({ orphan_id: "" }), TODAY).orphan_id).toBe("orphans.visits.errors.childRequired");
    expect(visitFormErrors(form({ visit_date: "2026-12-03" }), TODAY).visit_date).toBe("orphans.visits.errors.dateInFuture");
    expect(visitFormErrors(form({ outcome: "not_possible" }), TODAY).not_possible_reason).toBe("orphans.visits.errors.reasonRequired");
    expect(visitFormErrors(form({ outcome: "not_possible", not_possible_reason: "other" }), TODAY).note).toBe("orphans.visits.errors.noteRequired");
    expect(visitFormErrors(form(), TODAY)).toEqual({});
  });

  it("asks for every wellbeing area once the form is opened", () => {
    expect(visitFormErrors(form({ with_wellbeing: true }), TODAY).wellbeing).toBe("orphans.visits.errors.wellbeingIncomplete");
    expect(visitFormErrors(form({ with_wellbeing: true, wellbeing: WELLBEING }), TODAY)).toEqual({});
  });

  it("suggests the intake visit for a candidate and a presence visit otherwise", () => {
    expect(suggestedKind("candidate")).toBe("intake");
    expect(suggestedKind("active")).toBe("presence");
    expect(suggestedKind(undefined)).toBe("presence");
  });
});

describe("the queued item", () => {
  it("sends findings and the wellbeing form only for a visit that was made, coordinates with six decimals", () => {
    const done = buildVisitItem(form({ child_seen: "yes", same_address: "no", gps: { lat: 41.0123456789, lng: 28.9876543219, accuracy: 12 }, with_wellbeing: true, wellbeing: WELLBEING }));
    expect(done.visit).toMatchObject({ child_seen: true, same_address: false, same_caregiver: null, latitude: 41.012346, longitude: 28.987654, gps_accuracy: 12 });
    expect(done.wellbeing).toMatchObject({ assessed_on: TODAY, education: 1, client_uuid: expect.any(String) });
    expect(done.wellbeing!.client_uuid).not.toBe(done.client_uuid);

    const missed = buildVisitItem(form({ outcome: "not_possible", not_possible_reason: "family_moved", child_seen: "yes", with_wellbeing: true, wellbeing: WELLBEING }));
    expect(missed.visit).not.toHaveProperty("child_seen");
    expect(missed.visit.not_possible_reason).toBe("family_moved");
    expect(missed.wellbeing).toBeNull();
  });

  it("keeps both keys and every answer through 'Edit', so a re-send stores nothing twice", () => {
    const item = buildVisitItem(form({ school_attendance: "regular", note: "Aile iyi", with_wellbeing: true, wellbeing: WELLBEING, wellbeing_note: "Ödev desteği" }));
    const again = visitFormFromItem(item);
    expect(again.client_uuid).toBe(item.client_uuid);
    expect(again.wellbeing_uuid).toBe(item.wellbeing!.client_uuid);
    expect(buildVisitItem(again)).toEqual(item);
  });

  it("caches only number, name, next visit and status of a file, in the survey-prefixed database", () => {
    const full = { id: "o-1", file_number: "YT-000007", full_name: "Deniz Örnek", next_visit_date: "2027-01-10", status: "active", city: "Örnekşehir" } as unknown as OrphanRow;
    expect(visitFileOption(full)).toEqual({ id: "o-1", file_number: "YT-000007", full_name: "Deniz Örnek", next_visit_date: "2027-01-10", status: "active" });
    expect(orphanVisitDbName("u-1", "c-1")).toBe(`${surveyDbName("u-1", "c-1")}:orphan-visits`);
  });
});

describe("sending the queue (201 / 200 / 4xx / 5xx)", () => {
  const items = () => [
    buildVisitItem(form({ orphan_id: "o-1", with_wellbeing: true, wellbeing: WELLBEING })),
    buildVisitItem(form({ orphan_id: "o-2" })),
    buildVisitItem(form({ orphan_id: "o-3" })),
  ];

  it("posts each visit, then its wellbeing form linked to the stored visit; a repeat (200) counts as sent", async () => {
    const post = { visit: vi.fn(async (orphanId: string) => ({ id: `v-${orphanId}` })), wellbeing: vi.fn(async () => ({})) };
    const batch = items();
    const { results } = await visitSyncAdapter(post).sync(batch);
    expect(results.map((r) => r.status)).toEqual(["created", "created", "created"]);
    expect(post.visit).toHaveBeenCalledWith("o-1", expect.objectContaining({ client_uuid: batch[0]!.client_uuid }));
    expect(post.wellbeing).toHaveBeenCalledOnce();
    expect(post.wellbeing).toHaveBeenCalledWith("o-1", expect.objectContaining({ visit_id: "v-o-1", client_uuid: batch[0]!.wellbeing!.client_uuid }));
  });

  it("marks a refusal as rejected with its code and goes on with the next one", async () => {
    const post = {
      visit: vi.fn(async (orphanId: string) => {
        if (orphanId === "o-2") throw { status: 409, detail: "error.orphans.file_closed" };
        return { id: `v-${orphanId}` };
      }),
      wellbeing: vi.fn(async () => ({})),
    };
    const { results } = await visitSyncAdapter(post).sync(items());
    expect(results.map((r) => [r.status, r.error])).toEqual([["created", undefined], ["rejected", "error.orphans.file_closed"], ["created", undefined]]);
  });

  it("keeps this item and every later one for a retry when the server or the network is down", async () => {
    const down = { visit: vi.fn(async (orphanId: string) => {
      if (orphanId === "o-2") throw { status: 503, detail: "errors.unavailable" };
      return { id: `v-${orphanId}` };
    }), wellbeing: vi.fn(async () => ({})) };
    const { results } = await visitSyncAdapter(down).sync(items());
    expect(results.map((r) => r.status)).toEqual(["created", "retry", "retry"]);
    expect(down.visit).toHaveBeenCalledTimes(2);

    const offline = { visit: vi.fn(async () => { throw new TypeError("Failed to fetch"); }), wellbeing: vi.fn() };
    const answer = await visitSyncAdapter(offline).sync(items());
    expect(answer.results.map((r) => [r.status, r.error])).toEqual([["retry", "errors.network"], ["retry", "errors.network"], ["retry", "errors.network"]]);
  });
});

describe("what the device and the file keep and show", () => {
  it("keeps no child's name on the device, and labels by number alone when the name is not known", () => {
    const file = { id: "o-1", file_number: "YT-000007", full_name: "Deniz Örnek", next_visit_date: "2027-01-10", status: "active" as const };
    expect(storedVisitFile(file)).toEqual({ ...file, full_name: "" });
    expect(fileLabel(file)).toBe("YT-000007 · Deniz Örnek");
    expect(fileLabel(storedVisitFile(file))).toBe("YT-000007");
  });

  it("keeps the opened form's keys for its own child only; another child gets new ones", () => {
    const opened = form();
    expect(visitKeysFor(opened, "o-1")).toEqual({ client_uuid: opened.client_uuid, wellbeing_uuid: opened.wellbeing_uuid });
    const other = visitKeysFor(opened, "o-2");
    expect(other.client_uuid).not.toBe(opened.client_uuid);
    expect(other.wellbeing_uuid).not.toBe(opened.wellbeing_uuid);
    const blank = form({ orphan_id: "" });
    expect(visitKeysFor(blank, "o-2").client_uuid).toBe(blank.client_uuid);
  });

  it("shows the wellbeing protection score and its urgent mark to protection officers only", () => {
    const row = { ...WELLBEING, protection: 1, urgent_areas: ["protection", "education"] as ("protection" | "education")[] };
    const officer = wellbeingShown(row, true);
    expect(officer.areas.map((a) => a.area)).toContain("protection");
    expect(officer.urgent).toEqual(["protection", "education"]);
    const staff = wellbeingShown(row, false);
    expect(staff.areas.map((a) => a.area)).not.toContain("protection");
    expect(staff.urgent).toEqual(["education"]);
    expect(wellbeingShown({ ...row, protection: null, urgent_areas: [] }, true).areas.map((a) => a.area)).not.toContain("protection");
  });

  it("leaves out the health scores the server held back, and their urgent mark", () => {
    const row = { ...WELLBEING, health: null, psychosocial: null, urgent_areas: ["health", "education"] as ("health" | "education")[] };
    const shown = wellbeingShown(row, true);
    expect(shown.areas.map((a) => a.area)).toEqual(["nutrition", "shelter_care", "protection", "education"]);
    expect(shown.urgent).toEqual(["education"]);
  });
});
