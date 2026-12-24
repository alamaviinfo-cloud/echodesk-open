import { describe, expect, it } from "vitest";
import type { ProtectionConcern } from "~/types/orphanWorkflow";
import { canOpenDraft, closeBody, closeErrors, concernOrder, emptyCloseDraft, riskFamily } from "~/utils/orphanProtection";

const TODAY = "2026-12-02";
const concern = (overrides: Partial<ProtectionConcern>): ProtectionConcern => ({
  id: "k-1", household: { id: "h-1", code: "H-2026-0001" }, orphan: null, source: "manual", source_assessment_id: null,
  concern_type: "neglect", risk_level: "medium", status: "open", observed: "", actions_taken: "", reported_to_ministry: null,
  ministry_report_reason: "", reported_on: null, next_follow_up_on: null, closing_note: "", opened_by: null, opened_at: null,
  closed_by: null, closed_at: null, created_at: "2026-11-01T09:00:00Z", updated_at: "2026-11-01T09:00:00Z", ...overrides,
});

describe("closing a protection record", () => {
  it("needs the ministry question answered either way and why", () => {
    expect(closeErrors(emptyCloseDraft(), TODAY)).toEqual({
      reported: "orphans.protection.errors.reportedRequired",
      reason: "orphans.protection.errors.reasonRequired",
    });
    expect(closeErrors({ ...emptyCloseDraft(), reported: "no", reason: "Risk ortadan kalktı" }, TODAY)).toEqual({});
  });

  it("needs the day it was reported when yes, never a future one", () => {
    const yes = { ...emptyCloseDraft(), reported: "yes" as const, reason: "Ciddi risk" };
    expect(closeErrors(yes, TODAY).reported_on).toBe("orphans.protection.errors.reportedOnRequired");
    expect(closeErrors({ ...yes, reported_on: "2026-12-03" }, TODAY).reported_on).toBe("orphans.protection.errors.dateInFuture");
    expect(closeBody({ ...yes, reported_on: TODAY, closing_note: " Bakanlık devraldı " })).toEqual({
      reported_to_ministry: true, ministry_report_reason: "Ciddi risk", reported_on: TODAY, closing_note: "Bakanlık devraldı",
    });
    expect(closeBody({ ...emptyCloseDraft(), reported: "no", reason: "Gerek yok", reported_on: TODAY }).reported_on).toBeNull();
  });
});

describe("protection records on screen", () => {
  it("lists the highest risk first, then the nearest follow-up", () => {
    const rows = [
      concern({ id: "a", risk_level: "low" }),
      concern({ id: "b", risk_level: "immediate" }),
      concern({ id: "c", risk_level: "medium", next_follow_up_on: "2026-12-20" }),
      concern({ id: "d", risk_level: "medium", next_follow_up_on: "2026-12-05" }),
      concern({ id: "e", risk_level: "", status: "draft" }),
    ];
    expect([...rows].sort(concernOrder).map((c) => c.id)).toEqual(["b", "d", "c", "a", "e"]);
    expect(riskFamily("immediate")).toBe("problem");
  });

  it("opens a draft only once it has a type and a risk level", () => {
    expect(canOpenDraft(concern({ status: "draft", concern_type: "", risk_level: "high" }))).toBe(false);
    expect(canOpenDraft(concern({ status: "draft" }))).toBe(true);
    expect(canOpenDraft(concern({ status: "open" }))).toBe(false);
  });
});
