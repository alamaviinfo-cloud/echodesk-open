import { describe, expect, it } from "vitest";
import type { NeedFilterSummary, NeedKey } from "~/types/assessments";
import { needMatrix, needProgress, subEntries } from "~/utils/assessments/needs";
import { assessmentQuery, listFiltersFrom } from "~/composables/useAssessmentsApi";

const card = (key: NeedKey, unit: NeedFilterSummary["unit"], over: Partial<NeedFilterSummary> = {}): NeedFilterSummary => ({
  key, unit, households: 0, people: 0, count: 0, target: null, by_region: [], by_community: [], sub: {}, ...over,
});

describe("progress against a round's target", () => {
  it("is shown only when the round sets a target", () => {
    expect(needProgress({ count: 12, target: null })).toBeNull();
    expect(needProgress({ count: 12, target: 0 })).toBeNull();
  });

  it("fills the bar by share, rounds it and says what is left", () => {
    expect(needProgress({ count: 37, target: 120 })).toEqual({ count: 37, target: 120, percent: 31, remaining: 83, reached: false });
  });

  it("caps the bar at 100 when the count passes the target", () => {
    expect(needProgress({ count: 150, target: 120 })).toEqual({ count: 150, target: 120, percent: 100, remaining: 0, reached: true });
  });
});

describe("region and community tables", () => {
  it("count each need in its own unit and put the busiest rows first, the nameless last", () => {
    const filters = [
      card("children_support", "people", { by_region: [{ name: "Riverside", households: 3, people: 7 }, { name: "", households: 1, people: 2 }] }),
      card("monthly_food", "households", { by_region: [{ name: "Hillside", households: 5, people: 5 }, { name: "Riverside", households: 2, people: 2 }] }),
    ];
    const rows = needMatrix(filters, "by_region");
    expect(rows.map((r) => r.name)).toEqual(["Hillside", "Riverside", ""]);
    expect(rows[1]!.counts).toMatchObject({ children_support: 7, monthly_food: 2, livelihood: 0 });
    expect(rows[0]!.counts.monthly_food).toBe(5);
    expect(rows[2]!.counts.children_support).toBe(2);
  });

  it("lists sub-counts largest first", () => {
    expect(subEntries({ sub: { winter_kit: 2, hygiene_kit: 5 } })).toEqual([["hygiene_kit", 5], ["winter_kit", 2]]);
    expect(subEntries({ sub: {} })).toEqual([]);
  });
});

describe("list filters in the URL", () => {
  it("map onto the API's names and leave empty ones out", () => {
    const filters = listFiltersFrom({ q: "HHA", round: "r-1", todo: "1", review: undefined, region: "" });
    expect(filters).toMatchObject({ q: "HHA", round_id: "r-1", consent_missing: true, needs_review: false, region: undefined });
    expect(assessmentQuery({ ...filters })).toBe("?q=HHA&round_id=r-1&consent_missing=true");
    expect(assessmentQuery({})).toBe("");
  });
});
