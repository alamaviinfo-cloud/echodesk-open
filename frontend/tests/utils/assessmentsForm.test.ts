import { describe, expect, it } from "vitest";
import type { AssessmentDetail } from "~/types/assessments";
import { ALL_FIELDS, CHOICES, SECTIONS, sectionHidden } from "~/utils/assessments/choices";
import {
  buildPayload, canMakeNewVersion, candidateLabel, emptyForm, emptyMember, errorSection, formFromDetail, formFromPayload, hasAnswersNeedingConsent,
  memberIn, renamed,
  showsYouthNeeds, toInt, validateForm, type AssessmentFormState,
} from "~/utils/assessments/form";

const YEAR = 2026;

function filled(): AssessmentFormState {
  const state = emptyForm();
  state.round_id = "r-1";
  state.household = { mode: "new", id: null, label: "", new: { head_name: "  Ayşe Örnek ", phone: "0555 000 00 00", address: "", community: "Hillside", district: "", city: "Örnekşehir", country: "" } };
  state.data.visit_date = "2026-11-15";
  state.data.interview_place = "home";
  state.data.interview_place_other = "a café";
  state.data.consent_given = true;
  state.data.total_members = "4";
  state.data.monthly_rent = "6500.00";
  state.data.interventions = ["monthly_food", "orphan_sponsorship", "monthly_food", "not_a_key"];
  state.data.legal_status = "temporary_protection";
  state.data.document_type = "temporary_protection_id";
  state.data.document_number = "99123456";
  state.members = [{ ...emptyMember(), given_name: " Elif ", family_name: "Örnek", birth_year: "2015", gender: "female", relation: "child", school_work: "in_school" }];
  return state;
}

describe("the assessment payload (buildPayload)", () => {
  it("converts numbers, trims text, keeps only known choices and drops the 'other place' text unless the place is other", () => {
    const payload = buildPayload(filled());
    expect(payload.total_members).toBe(4);
    expect(payload.monthly_rent).toBe(6500);
    expect(payload.adults).toBeNull();
    expect(payload.visit_date).toBe("2026-11-15");
    expect(payload.left_origin_on).toBeNull();
    expect(payload.interventions).toEqual(["monthly_food", "orphan_sponsorship"]);
    expect(payload.consent_given).toBe(true);
    expect(payload.protection_concern).toBe(false);
    expect("interview_place_other" in payload).toBe(false);
    expect(payload.members).toEqual([
      { given_name: "Elif", family_name: "Örnek", birth_year: 2015, gender: "female", relation: "child", school_work: "in_school", needs: [], vocational_field: "" },
    ]);
  });

  it("keeps the document while the legal status is shared", () => {
    const payload = buildPayload(filled());
    expect(payload.document_type).toBe("temporary_protection_id");
    expect(payload.document_number).toBe("99123456");
  });

  it.each(["prefer_not_to_say", ""])("never sends a document when the legal status is %j", (status) => {
    const state = filled();
    state.data.legal_status = status;
    const payload = buildPayload(state);
    expect("document_type" in payload).toBe(false);
    expect("document_number" in payload).toBe(false);
    expect(payload.legal_status).toBe(status);
  });

  it("sends a new household block (head trimmed, head of household filled from it) or an existing household id", () => {
    const fresh = buildPayload(filled());
    expect(fresh.household).toEqual({ head_name: "Ayşe Örnek", phone: "0555 000 00 00", address: "", community: "Hillside", district: "", city: "Örnekşehir", country: "" });
    expect(fresh.household_id).toBeUndefined();
    expect(fresh.head_full_name).toBe("Ayşe Örnek");

    const state = filled();
    state.data.head_full_name = "Başka Reis";
    expect(buildPayload(state).head_full_name).toBe("Başka Reis");
    state.household = { ...state.household, mode: "existing", id: "h-9", label: "HH-9" };
    const existing = buildPayload(state);
    expect(existing.household_id).toBe("h-9");
    expect(existing.household).toBeUndefined();
  });

  it("links roster rows to a picked person or asks for a new one, never both", () => {
    const state = filled();
    state.members = [
      { ...emptyMember(), given_name: "A", beneficiary_id: "b-1", create_new: true },
      { ...emptyMember(), given_name: "B", create_new: true },
      { ...emptyMember(), given_name: "C" },
    ];
    const [linked, created, matched] = buildPayload(state).members;
    expect(linked).toMatchObject({ beneficiary_id: "b-1" });
    expect(linked).not.toHaveProperty("create_new");
    expect(created).toMatchObject({ create_new: true });
    expect(created).not.toHaveProperty("beneficiary_id");
    expect(matched).not.toHaveProperty("beneficiary_id");
    expect(matched).not.toHaveProperty("create_new");
  });

  it("adds the version it replaces, the GPS point (6 decimals) and the signature", () => {
    const state = filled();
    state.based_on_id = "a-1";
    state.gps = { lat: 41.0123456789, lng: 28.98765432, accuracy: 12 };
    state.signature = "data:image/png;base64,AAAA";
    const payload = buildPayload(state);
    expect(payload).toMatchObject({ based_on_id: "a-1", latitude: 41.012346, longitude: 28.987654, gps_accuracy: 12, consent_signature_data: "data:image/png;base64,AAAA" });
    expect(buildPayload(filled())).not.toHaveProperty("latitude");
  });
});

describe("client checks (validateForm)", () => {
  it("accepts a filled form", () => {
    expect(validateForm(filled(), YEAR)).toEqual({});
  });

  it("names the round, the household, numbers, years, amounts, dates and roster names", () => {
    const state = filled();
    state.round_id = "";
    state.household.new.head_name = " ";
    state.data.total_members = "120";
    state.data.head_birth_year = "2030";
    state.data.monthly_rent = "-5";
    state.data.left_origin_on = "2020-05-01";
    state.data.arrived_on = "2019-01-01";
    state.members = [{ ...emptyMember(), key: "row-x", given_name: "", birth_year: "1850" }];
    expect(validateForm(state, YEAR)).toEqual({
      round: "assessments.form.errors.round",
      household: "assessments.form.errors.household",
      total_members: "assessments.form.errors.count",
      head_birth_year: "assessments.form.errors.year",
      monthly_rent: "assessments.form.errors.amount",
      arrived_on: "assessments.form.errors.dates",
      "member.row-x.given_name": "assessments.form.errors.required",
      "member.row-x.birth_year": "assessments.form.errors.year",
    });
  });

  it("wants a picked household in the existing mode and at most 40 people", () => {
    const state = filled();
    state.household = { ...state.household, mode: "existing", id: null };
    state.members = Array.from({ length: 41 }, () => ({ ...emptyMember(), given_name: "X" }));
    const errors = validateForm(state, YEAR);
    expect(errors.household).toBe("assessments.form.errors.household");
    expect(errors.members).toBe("assessments.form.errors.tooManyMembers");
  });

  it("wants consent before identity and health answers, like the server (422 special_needs_consent)", () => {
    const state = filled();
    state.data.consent_given = false;
    // The filled form's legal status is a special answer: the error stands on the consent question (the visit).
    expect(validateForm(state, YEAR)).toEqual({ consent_given: "assessments.form.errors.specialNeedsConsent" });
    expect(errorSection("consent_given")).toBe("visit");
    // "Paylaşmak istemiyor" shares nothing; its hidden document is not sent either.
    state.data.legal_status = "prefer_not_to_say";
    expect(hasAnswersNeedingConsent(state.data)).toBe(false);
    expect(validateForm(state, YEAR)).toEqual({});
    for (const [key, value] of [["origin_country", " Example Country "], ["wg_walking", "some_difficulty"]] as const) {
      const one = filled();
      one.data.consent_given = false;
      one.data.legal_status = "";
      one.data.protection_concern = true;
      one.data[key] = value;
      expect(validateForm(one, YEAR), key).toEqual({ consent_given: "assessments.form.errors.specialNeedsConsent" });
    }
  });

  it("lets a protection concern be sent without consent", () => {
    const state = filled();
    state.data.consent_given = false;
    state.data.legal_status = "";
    state.data.protection_concern = true;
    expect(hasAnswersNeedingConsent(state.data)).toBe(false);
    expect(validateForm(state, YEAR)).toEqual({});
    expect(buildPayload(state).protection_concern).toBe(true);
  });

  it("maps every error to the part of the form that shows it", () => {
    expect(errorSection("round")).toBe("setup");
    expect(errorSection("household")).toBe("setup");
    expect(errorSection("member.row-1.given_name")).toBe("members");
    expect(errorSection("members")).toBe("members");
    expect(errorSection("arrived_on")).toBe("migration");
    expect(errorSection("monthly_rent")).toBe("housing");
    expect(errorSection("head_birth_year")).toBe("head");
  });

  it("reads whole numbers only", () => {
    expect(toInt("")).toBeNull();
    expect(toInt(" 7 ")).toBe(7);
    expect(toInt("7.5")).toBeNaN();
  });
});

const DETAIL: AssessmentDetail = {
  ...(Object.fromEntries(ALL_FIELDS.map((def) => [def.key, def.kind === "multi" ? [] : def.kind === "bool" ? false : def.kind === "int" || def.kind === "money" || def.kind === "date" ? null : ""])) as unknown as AssessmentDetail),
  id: "a-2", code: "HHA-001", version: 2, is_latest: true, previous_id: "a-1", source: "office", legacy_code: "",
  round: { id: "r-1", name: "HHA 2026", code_prefix: "HHA" },
  household: { id: "h-1", code: "HH-1", head_name: "Ayşe Örnek", community: "Hillside", city: "Örnekşehir", district: "" },
  collector_id: null, created_at: "2026-11-15T10:00:00Z", consent_signature_url: "", hidden: [],
  latitude: null, longitude: null, gps_accuracy: null,
  members: [{ id: "m-1", position: 0, beneficiary_id: "b-1", match_status: "linked", candidate_ids: [], needs: ["employment"], given_name: "Elif", family_name: "Örnek", birth_year: 2008, gender: "female", relation: "child", school_work: "working", vocational_field: "" }],
  review_count: 0,
  total_members: 4, monthly_rent: "6500.00", interventions: ["monthly_food"], legal_status: "prefer_not_to_say", visit_date: "2026-11-15",
};

describe("a new version from a saved one (formFromDetail)", () => {
  it("carries the answers, the household and the roster with its people, and names the version it replaces", () => {
    const state = formFromDetail(DETAIL);
    expect(state.based_on_id).toBe("a-2");
    expect(state.round_id).toBe("r-1");
    expect(state.household).toMatchObject({ mode: "existing", id: "h-1", label: "HH-1 · Ayşe Örnek" });
    expect(state.data.total_members).toBe("4");
    expect(state.data.monthly_rent).toBe("6500.00");
    expect(state.data.interventions).toEqual(["monthly_food"]);
    expect(state.members[0]).toMatchObject({ beneficiary_id: "b-1", given_name: "Elif", birth_year: "2008", needs: ["employment"] });
    const payload = buildPayload(state);
    expect(payload).toMatchObject({ based_on_id: "a-2", household_id: "h-1", total_members: 4, monthly_rent: 6500 });
    expect(payload.members[0]).toMatchObject({ beneficiary_id: "b-1" });
    expect(state.gps).toBeNull();
    expect(state.signature).toBeNull();
  });

  it("names the saved row for a row whose person is not told, also from the phone's queue", () => {
    const told = DETAIL.members[0]!;
    const state = formFromDetail({ ...DETAIL, links_hidden: true, members: [{ ...told, beneficiary_id: null, match_status: null }] });
    const payload = buildPayload(state);
    expect(payload.members[0]).toMatchObject({ given_name: told.given_name, birth_year: told.birth_year, previous_member_id: "m-1" });
    expect(payload.members[0]).not.toHaveProperty("beneficiary_id");
    expect(payload.members[0]).not.toHaveProperty("create_new");
    expect(buildPayload(formFromPayload(payload)).members[0]).toMatchObject({ previous_member_id: "m-1" });
    // A person chosen by hand, and a row that told its person, need no saved row.
    state.members[0]!.create_new = true;
    expect(buildPayload(state).members[0]).not.toHaveProperty("previous_member_id");
    expect(buildPayload(formFromDetail(DETAIL)).members[0]).not.toHaveProperty("previous_member_id");
  });

  it("notices a changed name on such a row, and never sends the earlier one", () => {
    const [row] = formFromDetail({ ...DETAIL, links_hidden: true }).members;
    expect(renamed(row!)).toBe(false);
    expect(renamed({ ...row!, given_name: " ELIF " })).toBe(false);
    expect(renamed({ ...row!, given_name: "Marlo" })).toBe(true);
    expect(memberIn(row!)).not.toHaveProperty("earlier_name");
    // Where the link is told, the row keeps its person and nothing is asked.
    expect(renamed({ ...formFromDetail(DETAIL).members[0]!, given_name: "Marlo" })).toBe(false);
  });

  it("is refused to a viewer who cannot see every level (a version by them would blank those values)", () => {
    expect(canMakeNewVersion(DETAIL)).toBe(true);
    expect(canMakeNewVersion({ hidden: ["protection"] })).toBe(false);
    expect(canMakeNewVersion({ hidden: ["sensitive", "identity", "health"] })).toBe(false);
    // Each special group hides its own sections only (a health reader sees health, not the legal status).
    const section = (key: string) => SECTIONS.find((s) => s.key === key)!;
    expect(sectionHidden(section("legal"), ["identity"])).toBe(true);
    expect(sectionHidden(section("migration"), ["identity"])).toBe(true);
    expect(sectionHidden(section("health"), ["sensitive", "identity", "protection"])).toBe(false);
    expect(sectionHidden(section("legal"), ["sensitive", "health", "protection"])).toBe(false);
    expect(sectionHidden(section("protection"), ["protection"])).toBe(true);
    expect(sectionHidden(section("housing"), ["sensitive", "identity", "health", "protection"])).toBe(false);
  });

  it("brings a queued phone submission back into the form unchanged", () => {
    const state = filled();
    state.gps = { lat: 41.5, lng: 29.25, accuracy: 8 };
    state.signature = "data:image/png;base64,BBBB";
    const payload = buildPayload(state);
    const back = formFromPayload(payload);
    expect(buildPayload(back)).toEqual(payload);
  });
});

describe("youth needs on roster rows", () => {
  it("are asked of people aged 14–30, or of children when the year is unknown", () => {
    expect(showsYouthNeeds({ birth_year: "2008", relation: "" }, YEAR)).toBe(true);
    expect(showsYouthNeeds({ birth_year: "2015", relation: "child" }, YEAR)).toBe(false);
    expect(showsYouthNeeds({ birth_year: "1980", relation: "child" }, YEAR)).toBe(false);
    expect(showsYouthNeeds({ birth_year: "", relation: "child" }, YEAR)).toBe(true);
    expect(showsYouthNeeds({ birth_year: "", relation: "spouse" }, YEAR)).toBe(false);
  });

  it("mirror the backend's choice lists", () => {
    expect(CHOICES.empowerment).toEqual(["scholarship", "vocational_training", "new_business", "business_support", "employment"]);
    expect(CHOICES.wg).toHaveLength(4);
    expect(CHOICES.interventions).toHaveLength(11);
  });
});

describe("candidateLabel", () => {
  const candidates = [{ id: "b-1", given_name: "Elif", family_name: "Örnekkız", birth_year: 2015 }];
  it("names the candidate the server sent, with the birth year", () => {
    expect(candidateLabel(candidates, "b-1")).toBe("Elif Örnekkız · 2015");
    expect(candidateLabel([{ ...candidates[0]!, family_name: "", birth_year: null }], "b-1")).toBe("Elif");
  });
  it("falls back to the registry name, then to nothing", () => {
    expect(candidateLabel(undefined, "b-2", (id) => (id === "b-2" ? "Ömer · 2018" : ""))).toBe("Ömer · 2018");
    expect(candidateLabel([], "b-3")).toBe("");
  });
});
