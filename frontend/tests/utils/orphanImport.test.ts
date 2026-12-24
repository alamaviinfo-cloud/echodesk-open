import { describe, expect, it } from "vitest";
import {
  IMPORT_NEEDS, duplicateText, fieldOptions, filterCounts, issueText, mappingOf, matchesFilter, resultRowsInOrder, rowFacts, rowName, sameMapping, valueText,
} from "~/utils/orphanImport";
import { makePreview, makeResult, makeRow } from "./orphanScreenFixtures";

const t = (key: string, params?: Record<string, unknown>) => (params ? `${key}:${JSON.stringify(params)}` : key);
const te = (key: string) => !key.endsWith(".unknown_code");

describe("orphan import helpers", () => {
  it("reads the mapping and compares two", () => {
    const preview = makePreview();
    expect(mappingOf(preview)).toEqual(["first_name", "last_name", "household_ref", null]);
    expect(sameMapping(["a", null], ["a", ""])).toBe(true);
    expect(sameMapping(["a"], ["b"])).toBe(false);
  });

  it("offers each field once and identity fields only to identity holders", () => {
    const preview = makePreview();
    const options = fieldOptions(preview, mappingOf(preview), 3, t);
    expect(options.map((o) => o.value)).not.toContain("id_number");
    expect(options.find((o) => o.value === "first_name")?.disabled).toBe(true);
    expect(options.find((o) => o.value === "date_of_birth")?.disabled).toBe(false);
    const holder = fieldOptions({ ...preview, identity_allowed: true }, mappingOf(preview), 0, t);
    expect(holder.map((o) => o.value)).toContain("id_number");
    expect(holder.find((o) => o.value === "first_name")?.disabled).toBe(false);
  });

  it("shows a column the server matched to an identity field, locked, to someone without the permission", () => {
    const preview = makePreview();
    const options = fieldOptions(preview, ["first_name", "last_name", "household_ref", "id_number"], 3, t);
    expect(options.find((o) => o.value === "id_number")).toEqual({
      value: "id_number", label: 'orphans.import.mapping.identityLocked:{"field":"orphans.import.fields.id_number"}', disabled: true,
    });
    // Other columns still never offer it.
    expect(fieldOptions(preview, ["first_name", "last_name", "household_ref", "id_number"], 2, t).map((o) => o.value)).not.toContain("id_number");
  });

  it("needs what the server checks: a name and a household, never the last name", () => {
    expect(Object.keys(IMPORT_NEEDS)).toEqual(["first_name", "household_ref"]);
    expect(Object.values(IMPORT_NEEDS).flat()).not.toContain("last_name");
    expect(IMPORT_NEEDS.first_name).toContain("full_name");
    expect(IMPORT_NEEDS.household_ref).toEqual(["household_ref", "household_head", "caregiver_name"]);
  });

  it("filters and counts rows", () => {
    const rows = makePreview().rows;
    expect(filterCounts(rows)).toEqual({ all: 3, problems: 2, errors: 1, duplicates: 1, warnings: 0, valid: 1 });
    const warned = makeRow({ warnings: [{ field: "first_name", code: "existing_child" }] });
    expect(matchesFilter(warned, "warnings")).toBe(true);
    expect(matchesFilter(warned, "valid")).toBe(true);
  });

  it("puts issues and duplicates into words", () => {
    expect(issueText({ field: "date_of_birth", code: "invalid_date" }, t, te)).toBe("orphans.import.fields.date_of_birth: orphans.import.issues.invalid_date");
    expect(issueText({ field: "first_name", code: "existing_child" }, t, te)).toBe("orphans.import.issues.existing_child");
    expect(issueText({ field: "status", code: "status_needs_decision" }, t, te)).toBe("orphans.import.issues.status_needs_decision");
    expect(issueText({ field: "date_of_birth", code: "age_out_of_intake_range" }, t, te)).toBe("orphans.import.fields.date_of_birth: orphans.import.issues.age_out_of_intake_range");
    expect(issueText({ field: "", code: "unknown_code" }, t, te)).toBe("orphans.import.issues.other");
    // A row code without import words of its own takes the module's error text (identity values without the permission).
    const known = (key: string) => key !== "orphans.import.issues.identity_forbidden";
    expect(issueText({ field: "id_number", code: "identity_forbidden" }, t, known)).toBe("orphans.import.fields.id_number: errors.error.orphans.identity_forbidden");
    expect(duplicateText({ source: "file", by: ["name"], row: 2 }, t)).toBe(
      'orphans.import.duplicate.inFile:{"row":2,"by":"orphans.import.duplicateBy.name"}',
    );
    expect(duplicateText({ source: "existing", by: ["id_number", "legacy_code"] }, t)).toBe(
      'orphans.import.duplicate.existing:{"by":"orphans.import.duplicateBy.id_number, orphans.import.duplicateBy.legacy_code"}',
    );
  });

  it("shows values as words in the field list's order, the name apart", () => {
    const row = makeRow({ values: { father_status: "deceased", first_name: "Deniz", last_name: "Örnek", date_of_birth: "2016-03-14", seeking_sponsor: true } });
    expect(rowName(row.values)).toBe("Deniz Örnek");
    expect(rowName({ first_name: "", last_name: "" })).toBe("");
    const facts = rowFacts(row, ["first_name", "date_of_birth", "father_status"]);
    expect(facts.map(([key]) => key)).toEqual(["date_of_birth", "father_status", "seeking_sponsor"]);
    const date = (iso: string) => `D(${iso})`;
    expect(valueText("date_of_birth", "2016-03-14", t, te, date)).toBe("D(2016-03-14)");
    expect(valueText("father_status", "deceased", t, te, date)).toBe("orphans.parentStatus.deceased");
    expect(valueText("seeking_sponsor", true, t, te, date)).toBe("common.yes");
    expect(valueText("grade", "3", t, te, date)).toBe("3");
  });

  it("lists failed rows first in a run's result", () => {
    expect(resultRowsInOrder(makeResult().rows).map((r) => r.row)).toEqual([3, 4, 2]);
  });
});
