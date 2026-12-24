import type {
  AssessmentCandidate, AssessmentData, AssessmentDetail, AssessmentField, AssessmentIn, MemberIn, NewHousehold,
} from "~/types/assessments";
import { ALL_FIELDS, CHOICES, fieldShown, SECTIONS, type FieldDef } from "~/utils/assessments/choices";
import { fold } from "~/utils/fold";

/**
 * The assessment form's state (office page and phone) and the one way it becomes an `AssessmentIn`. The state keeps
 * what inputs edit: text, chosen keys, numbers as their canonical text ("4", "6500.00", "" for none); the payload
 * converts them and leaves out what the answers hide (no document after "prefers not to say", no "other place"
 * text unless the place is "other") — the backend drops those too, but they never leave the device.
 */
export type FormValue = string | string[] | boolean;
export type AnswerData = Record<AssessmentField, FormValue>;

export interface MemberRow {
  /** Local key of the row (v-for); never sent. */
  key: string;
  beneficiary_id: string | null;
  create_new: boolean;
  /** The saved row this one was filled from, when it named no person: the server keeps the link it did not show. */
  previous_member_id: string | null;
  given_name: string;
  family_name: string;
  birth_year: string;
  gender: string;
  relation: string;
  school_work: string;
  needs: string[];
  vocational_field: string;
  /** The name in the earlier version, kept only when the server does not tell which person the row is; never sent. */
  earlier_name?: string;
}

export interface HouseholdChoice {
  mode: "existing" | "new";
  id: string | null;
  /** What the form shows for a picked household (code · head); never sent. */
  label: string;
  new: NewHousehold;
}

export interface GpsPoint {
  lat: number;
  lng: number;
  accuracy: number | null;
}

export interface AssessmentFormState {
  round_id: string;
  household: HouseholdChoice;
  based_on_id: string | null;
  data: AnswerData;
  members: MemberRow[];
  gps: GpsPoint | null;
  /** A drawn consent signature as a PNG data URL. */
  signature: string | null;
}

export const MAX_MEMBERS = 40;
const COUNT_MAX = 99;
const RENT_MAX = 10_000_000;
const YEAR_MIN = 1900;

let rowSeq = 0;
export const newRowKey = () => `row-${++rowSeq}`;

export const emptyHousehold = (): NewHousehold => ({ head_name: "", phone: "", address: "", community: "", district: "", city: "", country: "" });

export function emptyData(): AnswerData {
  return Object.fromEntries(ALL_FIELDS.map((def) => [def.key, def.kind === "multi" ? [] : def.kind === "bool" ? false : ""])) as AnswerData;
}

export function emptyMember(): MemberRow {
  return {
    key: newRowKey(), beneficiary_id: null, create_new: false, previous_member_id: null, given_name: "", family_name: "",
    birth_year: "", gender: "", relation: "", school_work: "", needs: [], vocational_field: "",
  };
}

export function emptyForm(): AssessmentFormState {
  return {
    round_id: "", household: { mode: "new", id: null, label: "", new: emptyHousehold() }, based_on_id: null, data: emptyData(),
    members: [], gps: null, signature: null,
  };
}

const text = (value: FormValue | undefined) => (typeof value === "string" ? value.trim() : "");

/** "" → null; a whole number → it; anything else → NaN (validation names it). */
export function toInt(value: FormValue | undefined): number | null {
  const raw = text(value);
  if (!raw) return null;
  return /^\d+$/.test(raw) ? Number(raw) : Number.NaN;
}

/** Canonical decimal text ("6500.50") → number; "" → null. */
export function toAmount(value: FormValue | undefined): number | null {
  const raw = text(value);
  if (!raw) return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : Number.NaN;
}

function valueFor(def: FieldDef, raw: FormValue | undefined): AssessmentData[AssessmentField] {
  switch (def.kind) {
    case "multi": {
      const allowed: readonly string[] = CHOICES[def.choices!];
      return [...new Set(Array.isArray(raw) ? raw : [])].filter((key) => allowed.includes(key));
    }
    case "bool":
      return raw === true;
    case "int":
      return toInt(raw);
    case "money":
      return toAmount(raw);
    case "date":
      return text(raw) || null;
    default:
      return text(raw);
  }
}

export function memberIn(row: MemberRow): MemberIn {
  const out: MemberIn = {
    given_name: row.given_name.trim(),
    family_name: row.family_name.trim(),
    birth_year: toInt(row.birth_year),
    gender: row.gender,
    relation: row.relation,
    school_work: row.school_work,
    needs: [...new Set(row.needs)],
    vocational_field: row.vocational_field.trim(),
  };
  if (row.beneficiary_id) out.beneficiary_id = row.beneficiary_id;
  else if (row.create_new) out.create_new = true;
  else if (row.previous_member_id) out.previous_member_id = row.previous_member_id;
  return out;
}

const round6 = (n: number) => Math.round(n * 1e6) / 1e6;

/** The body of `POST /assessments` (and, with `client_uuid`, of a phone sync item). */
export function buildPayload(state: AssessmentFormState): AssessmentIn {
  const data: Partial<Record<AssessmentField, AssessmentData[AssessmentField]>> = {};
  for (const def of ALL_FIELDS) {
    if (fieldShown(def, state.data)) data[def.key] = valueFor(def, state.data[def.key]);
  }
  const payload: AssessmentIn = { ...(data as Partial<AssessmentData>), round_id: state.round_id, members: state.members.map(memberIn) };
  if (state.household.mode === "existing" && state.household.id) {
    payload.household_id = state.household.id;
  } else {
    const fresh = Object.fromEntries(Object.entries(state.household.new).map(([key, value]) => [key, value.trim()])) as unknown as NewHousehold;
    payload.household = fresh;
    // The head typed in the household block is the head of household unless the form names another.
    if (!payload.head_full_name) payload.head_full_name = fresh.head_name;
  }
  if (state.based_on_id) payload.based_on_id = state.based_on_id;
  if (state.gps) {
    payload.latitude = round6(state.gps.lat);
    payload.longitude = round6(state.gps.lng);
    payload.gps_accuracy = state.gps.accuracy;
  }
  if (state.signature) payload.consent_signature_data = state.signature;
  return payload;
}

export type FormErrors = Record<string, string>;

/**
 * The special-category groups whose values need recorded consent. The protection concern is left out on purpose:
 * a worker notes a worry about a child even when the family refuses consent.
 */
const CONSENT_LEVELS: readonly string[] = ["identity", "health"];
const NOT_SHARED = "prefer_not_to_say";

const answered = (value: FormValue | undefined) =>
  Array.isArray(value) ? value.length > 0 : typeof value === "boolean" ? value : !["", NOT_SHARED].includes(text(value));

/**
 * The form holds an answer that needs consent (migration, legal status, health) and will be sent: the backend's
 * `groups_needing_consent` ("prefers not to say" is no answer, hidden questions are not sent).
 */
export function hasAnswersNeedingConsent(data: AnswerData): boolean {
  return SECTIONS.some((section) => CONSENT_LEVELS.includes(section.level)
    && section.fields.some((def) => fieldShown(def, data) && answered(data[def.key])));
}

const yearProblem = (value: number | null, thisYear: number) =>
  value === null ? null : Number.isNaN(value) || value < YEAR_MIN || value > thisYear ? "year" : null;

/**
 * Client checks that mirror the backend's (`AssessmentIn`): keys are field keys, `round`, `household`,
 * `members` and `member.<row key>.<field>`; values are `assessments.form.errors.<name>`.
 */
export function validateForm(state: AssessmentFormState, thisYear: number): FormErrors {
  const errors: FormErrors = {};
  const fail = (key: string, name: string) => void (errors[key] = `assessments.form.errors.${name}`);
  if (!state.round_id) fail("round", "round");
  if (state.household.mode === "existing" ? !state.household.id : !state.household.new.head_name.trim()) fail("household", "household");
  for (const def of ALL_FIELDS) {
    if (!fieldShown(def, state.data)) continue;
    const raw = state.data[def.key];
    if (def.kind === "int") {
      const n = toInt(raw);
      if (def.key === "head_birth_year") {
        const problem = yearProblem(n, thisYear);
        if (problem) fail(def.key, problem);
      } else if (n !== null && (Number.isNaN(n) || n > COUNT_MAX)) fail(def.key, "count");
    } else if (def.kind === "money") {
      const n = toAmount(raw);
      if (n !== null && (Number.isNaN(n) || n < 0 || n > RENT_MAX)) fail(def.key, "amount");
    }
  }
  // Identity and health answers are kept only with consent (the server answers 422 special_needs_consent otherwise).
  if (state.data.consent_given !== true && hasAnswersNeedingConsent(state.data)) fail("consent_given", "specialNeedsConsent");
  const left = text(state.data.left_origin_on);
  const arrived = text(state.data.arrived_on);
  if (left && arrived && arrived < left) fail("arrived_on", "dates");
  if (state.members.length > MAX_MEMBERS) fail("members", "tooManyMembers");
  for (const row of state.members) {
    if (!row.given_name.trim()) fail(`member.${row.key}.given_name`, "required");
    const problem = yearProblem(toInt(row.birth_year), thisYear);
    if (problem) fail(`member.${row.key}.birth_year`, problem);
  }
  return errors;
}

const asText = (value: unknown) => (value === null || value === undefined ? "" : String(value));

/** Saved values (a detail or a queued payload) back into the form's data. */
export function dataFrom(values: Partial<AssessmentData>): AnswerData {
  const data = emptyData();
  for (const def of ALL_FIELDS) {
    const value = values[def.key];
    if (value === undefined) continue;
    if (def.kind === "multi") data[def.key] = Array.isArray(value) ? [...value] : [];
    else if (def.kind === "bool") data[def.key] = value === true;
    else if (def.kind === "money") data[def.key] = value === null || value === "" ? "" : Number(value).toFixed(2);
    else data[def.key] = asText(value);
  }
  return data;
}

export function rowFrom(member: Partial<MemberIn> & { given_name: string }): MemberRow {
  return {
    ...emptyMember(),
    beneficiary_id: member.beneficiary_id ?? null,
    create_new: !!member.create_new,
    previous_member_id: member.previous_member_id ?? null,
    given_name: member.given_name,
    family_name: member.family_name ?? "",
    birth_year: asText(member.birth_year),
    gender: member.gender ?? "",
    relation: member.relation ?? "",
    school_work: member.school_work ?? "",
    needs: [...(member.needs ?? [])],
    vocational_field: member.vocational_field ?? "",
  };
}

const fullName = (person: { given_name: string; family_name: string }) => `${person.given_name.trim()} ${person.family_name.trim()}`;

/** Whether a row of an earlier version now carries another name: it may be a correction or somebody else. */
export const renamed = (row: MemberRow) => row.earlier_name !== undefined && fold(fullName(row)) !== fold(row.earlier_name);

/**
 * A new version of a saved assessment: its answers and roster (rows keep their person, so nobody is matched again; a
 * row that names none, as with `links_hidden`, names the saved row instead and the server keeps what it knows of it),
 * the same household, `based_on_id` = this version. GPS and the signature belong to a visit and start empty.
 */
export function formFromDetail(detail: AssessmentDetail): AssessmentFormState {
  return {
    ...emptyForm(),
    round_id: detail.round.id,
    household: { mode: "existing", id: detail.household.id, label: householdLabel(detail.household), new: emptyHousehold() },
    based_on_id: detail.id,
    data: dataFrom(detail),
    members: detail.members.map((m) => ({
      ...rowFrom(m),
      previous_member_id: m.beneficiary_id ? null : m.id,
      ...(detail.links_hidden ? { earlier_name: fullName(m) } : {}),
    })),
  };
}

/** A queued phone submission back in the form ("Edit" after a refusal). */
export function formFromPayload(payload: AssessmentIn, label = ""): AssessmentFormState {
  const state = emptyForm();
  state.round_id = payload.round_id;
  state.household = payload.household_id
    ? { mode: "existing", id: payload.household_id, label, new: emptyHousehold() }
    : { mode: "new", id: null, label: "", new: { ...emptyHousehold(), ...payload.household } };
  state.based_on_id = payload.based_on_id ?? null;
  state.data = dataFrom(payload);
  state.members = payload.members.map((m) => rowFrom(m));
  if (typeof payload.latitude === "number" && typeof payload.longitude === "number") {
    state.gps = { lat: payload.latitude, lng: payload.longitude, accuracy: payload.gps_accuracy ?? null };
  }
  state.signature = payload.consent_signature_data ?? null;
  return state;
}

export function householdLabel(household: { code: string; head_name: string }): string {
  return [household.code, household.head_name].filter(Boolean).join(" · ");
}

/**
 * The name on a review row's "Link: …" button: the candidate the server sent (sensitive readers), else the
 * registry's name (`beneficiaries.view`), else "" (the caller shows "Candidate n").
 */
export function candidateLabel(
  candidates: AssessmentCandidate[] | undefined, id: string, registryName: (id: string) => string = () => "",
): string {
  const found = candidates?.find((c) => c.id === id);
  if (found) {
    const name = [found.given_name, found.family_name].filter(Boolean).join(" ");
    return [name, found.birth_year ? String(found.birth_year) : ""].filter(Boolean).join(" · ");
  }
  return registryName(id);
}

/** A viewer who cannot see a level of this version would save blanks over it: only someone who sees all may. */
export const canMakeNewVersion = (detail: Pick<AssessmentDetail, "hidden">) => detail.hidden.length === 0;

const YOUTH_RELATIONS = ["child", "grandchild", "sibling"];

/** A youth's own empowerment needs are asked on their roster row ("separately for each young person"). */
export function showsYouthNeeds(row: Pick<MemberRow, "birth_year" | "relation">, thisYear: number): boolean {
  const year = toInt(row.birth_year);
  if (year !== null && !Number.isNaN(year)) {
    const age = thisYear - year;
    return age >= 14 && age <= 30;
  }
  return YOUTH_RELATIONS.includes(row.relation);
}

/** The form part an error key belongs to: "setup" (round, household), a section key, or "members" for roster rows. */
export function errorSection(key: string): string {
  if (key === "round" || key === "household") return "setup";
  if (key === "members" || key.startsWith("member.")) return "members";
  return SECTIONS.find((section) => section.fields.some((def) => def.key === key))?.key ?? "setup";
}
