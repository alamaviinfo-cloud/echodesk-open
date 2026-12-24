import type {
  AssentWarning,
  ChildAssent,
  ConsentPurpose,
  DocumentProblem,
  MediaKind,
  OrphanClass,
  OrphanDocumentType,
  OrphanFilters,
  OrphanStatus,
  ParentStatus,
  PersonRef,
} from "~/types/orphans";
import type { FilterModel } from "~/utils/filterBar";
import type { StatusFamily } from "~/utils/status";
import { isClient } from "~/utils/env";

/**
 * Child files: the coded lists of the backend's `apps/orphans/choices.py` (the keys are the contract; the words live in
 * the `orphans` messages), the computed class of `apps/orphans/classify.py`, and the list's URL filters.
 */

export const ORPHAN_STATUSES = [
  "candidate", "in_verification", "awaiting_decision", "not_eligible", "active", "suspended", "exited",
] as const satisfies readonly OrphanStatus[];
export const PARENT_STATUSES = ["alive", "deceased", "missing", "detained", "abandoned", "unknown"] as const satisfies readonly ParentStatus[];
/** The six groups an organization may take in; `none` is computed only. */
export const ORPHAN_CLASSES = [
  "paternal", "maternal", "double", "father_missing", "both_missing", "abandoned",
] as const satisfies readonly Exclude<OrphanClass, "none">[];
export const LOSS_CAUSES = ["illness", "accident", "war", "disaster", "other", "unknown"] as const;
export const EVIDENCE = ["document", "caregiver_declaration", "witnesses", "partner_confirmation", "home_visit", "none"] as const;
export const VERIFICATIONS = ["unverified", "pending", "verified", "rejected"] as const;
export const LIVES_WITH = [
  "mother", "father", "grandparent", "uncle_aunt", "sibling", "other_relative", "non_relative", "institution",
] as const;
export const LEGAL_REPRESENTATIVES = ["custodial_parent", "court_guardian", "de_facto_caregiver"] as const;
export const CAREGIVER_WORK = ["regular", "daily", "self_employed", "unemployed", "homemaker", "retired", "other"] as const;
export const SCHOOL_TYPES = ["preschool", "primary", "middle", "high", "vocational", "religious", "university", "other"] as const;
export const NOT_ATTENDING_REASONS = ["too_young", "cost", "work", "distance", "documents", "disability", "language", "other"] as const;
export const ATTENDANCE = ["regular", "irregular", "rare"] as const;
export const PERFORMANCE = ["above", "average", "below"] as const;
export const EXIT_ROUTES = ["age_limit", "scholarship", "self_sufficient", "other"] as const;
export const GENERAL_HEALTH = ["good", "fair", "poor"] as const;
export const VACCINATION = ["complete", "incomplete", "unknown"] as const;
/** Washington Group short set: asked by function, never by diagnosis. */
export const FUNCTION_DOMAINS = ["seeing", "hearing", "walking", "remembering", "self_care", "communicating"] as const;
export const FUNCTION_LEVELS = ["no_difficulty", "some", "a_lot", "cannot"] as const;
export const MEDIA_KINDS = ["id_photo", "drawing", "hands", "from_behind", "from_afar"] as const satisfies readonly MediaKind[];
/** Images that never show a face; the ID photo is for the file only. */
export const FACELESS_KINDS: readonly MediaKind[] = ["drawing", "hands", "from_behind", "from_afar"];
export const CONSENT_PURPOSES = ["registration", "image_use", "transfer_abroad"] as const satisfies readonly ConsentPurpose[];
export const CONSENT_METHODS = ["signature", "thumbprint", "verbal_witness"] as const;
export const CHILD_ASSENTS = ["given", "refused", "informed", "not_asked"] as const;
export const GENDERS = ["male", "female", "other"] as const;

/** The reason codes a status carries (choices.STATUS_REASONS); a status without a list takes no reason. */
export const STATUS_REASONS: Partial<Record<OrphanStatus, readonly string[]>> = {
  not_eligible: ["class_not_accepted", "age_out_of_range", "need_not_established", "documents_missing", "duplicate", "other"],
  suspended: ["unreachable", "document_expired", "under_review", "other"],
  exited: [
    "age_limit", "scholarship_transfer", "self_sufficient", "transfer_other_org",
    "child_died", "moved", "unreachable_3m", "left_school", "mother_remarried_no_need", "child_married", "family_request",
    "consent_withdrawn", "misuse", "supported_elsewhere", "duplicate_record", "wrong_record",
  ],
};

/** A file opened by mistake can be deleted only while it is one of these (backend files.DELETABLE). */
export const DELETABLE_STATUSES: readonly OrphanStatus[] = ["candidate", "not_eligible"];

/** Coded fields → their word list in the overlay (forms, history values). */
export const CHOICE_LABELS: Record<string, { prefix: string; values: readonly string[] }> = {
  father_status: { prefix: "orphans.parentStatus", values: PARENT_STATUSES },
  mother_status: { prefix: "orphans.parentStatus", values: PARENT_STATUSES },
  father_cause: { prefix: "orphans.causes", values: LOSS_CAUSES },
  mother_cause: { prefix: "orphans.causes", values: LOSS_CAUSES },
  father_evidence: { prefix: "orphans.evidence", values: EVIDENCE },
  mother_evidence: { prefix: "orphans.evidence", values: EVIDENCE },
  father_verification: { prefix: "orphans.verification", values: VERIFICATIONS },
  mother_verification: { prefix: "orphans.verification", values: VERIFICATIONS },
  lives_with: { prefix: "orphans.livesWith", values: LIVES_WITH },
  legal_representative: { prefix: "orphans.legalRep", values: LEGAL_REPRESENTATIVES },
  caregiver_work: { prefix: "orphans.work", values: CAREGIVER_WORK },
  school_type: { prefix: "orphans.schoolTypes", values: SCHOOL_TYPES },
  not_attending_reason: { prefix: "orphans.notAttending", values: NOT_ATTENDING_REASONS },
  attendance: { prefix: "orphans.attendance", values: ATTENDANCE },
  performance: { prefix: "orphans.performance", values: PERFORMANCE },
  planned_exit_route: { prefix: "orphans.exitRoutes", values: EXIT_ROUTES },
  orphan_class: { prefix: "orphans.classes", values: [...ORPHAN_CLASSES, "none"] },
  status: { prefix: "orphans.statuses", values: ORPHAN_STATUSES },
  gender: { prefix: "orphans.genders", values: GENDERS },
  "child.gender": { prefix: "orphans.genders", values: GENDERS },
};

type Translate = (key: string, params?: Record<string, unknown>) => string;

/** Select options of one coded list. */
export function choiceOptions(t: Translate, prefix: string, values: readonly string[]): { value: string; label: string }[] {
  return values.map((value) => ({ value, label: t(`${prefix}.${value}`) }));
}

const GONE: readonly string[] = ["missing", "detained"];

/** The computed class (backend classify.orphan_class): the father's side decides first. */
export function orphanClass(father: ParentStatus | string, mother: ParentStatus | string): OrphanClass {
  const fatherDead = father === "deceased";
  const motherDead = mother === "deceased";
  if (fatherDead && motherDead) return "double";
  if (fatherDead) return "paternal";
  if (GONE.includes(father) && GONE.includes(mother)) return "both_missing";
  if (GONE.includes(father)) return "father_missing";
  if (motherDead) return "maternal";
  if (father === "abandoned") return "abandoned";
  return "none";
}

type Group = Exclude<OrphanClass, "none">;
const DEAD: readonly string[] = ["deceased"];
/** (father's statuses, mother's statuses; null = any) that put a child in each programme group (classify.GROUPS). */
const GROUPS: Record<Group, [readonly string[], readonly string[] | null]> = {
  paternal: [DEAD, null],
  maternal: [PARENT_STATUSES.filter((status) => status !== "deceased"), DEAD],
  double: [DEAD, DEAD],
  father_missing: [GONE, null],
  both_missing: [GONE, GONE],
  abandoned: [["abandoned"], null],
};

/**
 * Every programme group the child is in (backend classify.matching_classes, the server's `classes`), in the list's
 * order: a child can be in several (both parents deceased: `paternal` and `double`); `orphanClass` is one label.
 */
export function orphanClasses(father: ParentStatus | string, mother: ParentStatus | string): Group[] {
  return ORPHAN_CLASSES.filter((group) => {
    const [fathers, mothers] = GROUPS[group];
    return fathers.includes(father) && (!mothers || mothers.includes(mother));
  });
}

/** Whether the organization takes the child in: any of its groups is accepted (an empty setting = all six). */
export function classAccepted(classes: readonly string[], accepted: readonly string[] | null | undefined): boolean {
  const chosen = (accepted ?? []).filter((value) => (ORPHAN_CLASSES as readonly string[]).includes(value));
  const pool: readonly string[] = chosen.length ? chosen : ORPHAN_CLASSES;
  return classes.some((group) => pool.includes(group));
}

/** The class in words: its label, then the other groups the child is in ("Double orphan (also: paternal orphan)"). */
export function classWords(t: Translate, label: OrphanClass, classes: readonly string[] | undefined): string {
  const main = t(`orphans.classes.${label}`);
  const others = (classes ?? []).filter((group) => group !== label).map((group) => t(`orphans.classes.${group}`));
  return others.length ? `${main} (${t("orphans.summary.alsoIn", { classes: others.join(", ") })})` : main;
}

/** A row of `GET /charities/{id}/members` as the worker pickers read it. */
export interface StaffMemberRow {
  user_id: string;
  user_name: string;
  status: string;
  is_owner?: boolean;
  role_ids?: string[];
}

/** Active members as people; ids are user ids. */
export const activeStaff = (members: readonly StaffMemberRow[]): PersonRef[] =>
  members.filter((m) => m.status === "active").map((m) => ({ id: m.user_id, name: m.user_name }));

/**
 * Who can be a file's responsible worker: active staff who may edit a file — owners, or
 * `orphans.program` with `orphans.edit` or `orphans.edit_assigned` through their roles (the server's `may_edit`).
 * Without the roles (`null`, not readable) everyone active is offered.
 */
export function fileWorkers(members: readonly StaffMemberRow[], roles: readonly { id: string; permissions: readonly string[] }[] | null): PersonRef[] {
  if (!roles) return activeStaff(members);
  const granted = new Map(roles.map((role) => [role.id, role.permissions] as const));
  const mayEdit = (m: StaffMemberRow) => {
    if (m.is_owner) return true;
    const held = new Set((m.role_ids ?? []).flatMap((id) => granted.get(id) ?? []));
    return held.has("orphans.program") && (held.has("orphans.edit") || held.has("orphans.edit_assigned"));
  };
  return activeStaff(members.filter(mayEdit));
}

// ── the child's own say on a consent (backend choices.ASSENT_BANDS, checklist.consent_in_force) ──

export type AssentBand = "under_7" | "7_11" | "12_plus";
export const ASSENT_BANDS: readonly [AssentBand, number, number][] = [["under_7", 0, 6], ["7_11", 7, 11], ["12_plus", 12, 200]];

/** Whole years from one ISO date to another (no Date parsing of "YYYY-MM-DD"). */
function yearsBetween(birth: string, day: string): number | null {
  const [by, bm, bd] = birth.split("-").map(Number);
  const [dy, dm, dd] = day.split("-").map(Number);
  if (![by, bm, bd, dy, dm, dd].every((n) => Number.isFinite(n))) return null;
  return dy! - by! - (dm! < bm! || (dm === bm && dd! < bd!) ? 1 : 0);
}

/** The child's age band on the day a consent is given ("" when the birth date is unknown). */
export function assentBand(birth: string | null | undefined, day: string): AssentBand | "" {
  const age = birth && day ? yearsBetween(birth, day) : null;
  if (age === null) return "";
  return ASSENT_BANDS.find(([, low, high]) => low <= age && age <= high)?.[0] ?? "";
}

/** Why the band behind a new consent may be wrong (checklist.assent_warning): no birth date, or an estimated one. */
export function assentWarningFor(birth: { date: string | null; estimated: boolean }): AssentWarning {
  if (!birth.date) return "age_unknown";
  return birth.estimated ? "age_estimated" : "";
}

/** The child's say lets a consent hold: never after a refusal, and from 12 only when the child agreed. */
export function assentHolds(band: AssentBand | "", assent: ChildAssent | string): boolean {
  if (assent === "refused") return false;
  return band !== "12_plus" || assent === "given";
}

const STATUS_FAMILY: Record<OrphanStatus, StatusFamily> = {
  candidate: "draft",
  in_verification: "waiting",
  awaiting_decision: "waiting",
  not_eligible: "closed",
  active: "active",
  suspended: "problem",
  exited: "closed",
};

export function statusFamily(status: OrphanStatus): StatusFamily {
  return STATUS_FAMILY[status] ?? "draft";
}

export function problemFamily(problem: DocumentProblem): StatusFamily {
  if (problem === "missing" || problem === "expired") return "problem";
  if (problem === "expiring") return "waiting";
  return "done";
}

/** The parent fields that matter only once the parent is not alive (date, cause, evidence, verification). */
export function parentDetailsShown(status: ParentStatus | string): boolean {
  return status !== "alive" && status !== "unknown";
}

// ── the list's filters (kept in the URL; saved views keep them too, never data) ──

/** Every key the list keeps in the URL. */
export const LIST_QUERY_KEYS = [
  "q", "orphan_class", "status", "age_min", "age_max", "gender", "community", "country", "source_partner", "source_period", "worker", "missing_documents",
  "waiting", "custom",
] as const;
export const ARRAY_FILTER_KEYS = ["orphan_class", "status", "custom"] as const;

const single = (value: FilterModel[string] | undefined) => (Array.isArray(value) ? value[0] : value) ?? "";
const list = (value: FilterModel[string] | undefined) => (Array.isArray(value) ? value : value ? [value] : []);
const age = (value: string) => (/^\d{1,2}$/.test(value) ? Number(value) : null);
const yesNo = (value: string) => (value === "1" ? true : value === "0" ? false : null);

/**
 * The URL filter model → the list API's filters (unknown values dropped, so an old link never answers 400).
 */
export function filtersFromModel(model: FilterModel): OrphanFilters {
  const out: OrphanFilters = {};
  const q = single(model.q).trim();
  if (q) out.q = q.slice(0, 100);
  const statuses = list(model.status).filter((s) => (ORPHAN_STATUSES as readonly string[]).includes(s));
  if (statuses.length) out.status = statuses;
  const classes = list(model.orphan_class).filter((c) => (ORPHAN_CLASSES as readonly string[]).includes(c) || c === "none");
  if (classes.length) out.orphan_class = classes;
  const gender = single(model.gender);
  if ((GENDERS as readonly string[]).includes(gender)) out.gender = gender;
  const min = age(single(model.age_min));
  const max = age(single(model.age_max));
  if (min !== null) out.age_min = min;
  if (max !== null) out.age_max = max;
  const waiting = yesNo(single(model.waiting));
  if (waiting !== null) out.waiting = waiting;
  for (const key of ["community", "country", "source_partner", "source_period"] as const) {
    const value = single(model[key]).trim();
    if (value) out[key] = value.slice(0, 100);
  }
  const worker = single(model.worker);
  if (worker === "me" || worker === "none" || /^[0-9a-f-]{36}$/i.test(worker)) out.worker = worker;
  const missing = yesNo(single(model.missing_documents));
  if (missing !== null) out.missing_documents = missing;
  // The organization's choice and yes/no fields, `key:value` (the server refuses a sensitive or unknown one).
  const custom = list(model.custom).filter((pair) => /^[a-z][a-z0-9_]{0,39}:.{1,120}$/.test(pair)).slice(0, 10);
  if (custom.length) out.custom = custom;
  return out;
}

/** The list API's query string (repeated keys for lists). */
export function orphanListQuery(filters: OrphanFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((item) => params.append(key, String(item)));
    else params.set(key, String(value));
  }
  return params.toString();
}

// ── saved views: a per-viewer convenience in this browser (filters only; never the search text, never data) ──

export interface SavedView {
  name: string;
  filters: FilterModel;
}

const VIEWS_PREFIX = "orphans:views:";
const MAX_VIEWS = 12;
/** The search box may hold a child's name: it is never saved. */
const SAVABLE_KEYS: readonly string[] = LIST_QUERY_KEYS.filter((key) => key !== "q");

export function savableFilters(model: FilterModel): FilterModel {
  const out: FilterModel = {};
  for (const key of SAVABLE_KEYS) {
    const value = model[key];
    if (Array.isArray(value) ? value.length : value) out[key] = Array.isArray(value) ? [...value] : String(value);
  }
  return out;
}

function storage(): Storage | null {
  try {
    return isClient ? window.localStorage : null;
  } catch {
    return null;
  }
}

export function readSavedViews(charityId: string): SavedView[] {
  try {
    const raw = storage()?.getItem(VIEWS_PREFIX + charityId);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((view): view is SavedView => !!view && typeof view.name === "string" && typeof view.filters === "object" && view.filters !== null)
      .map((view) => ({ name: view.name.slice(0, 60), filters: savableFilters(view.filters) }))
      .slice(0, MAX_VIEWS);
  } catch {
    return [];
  }
}

function writeSavedViews(charityId: string, views: SavedView[]): boolean {
  try {
    const store = storage();
    if (!store) return false;
    store.setItem(VIEWS_PREFIX + charityId, JSON.stringify(views.slice(0, MAX_VIEWS)));
    return true;
  } catch {
    return false;
  }
}

/** Saves (or replaces by name) a view; answers the new list, or null when the browser keeps nothing. */
export function saveView(charityId: string, name: string, model: FilterModel): SavedView[] | null {
  const clean = name.trim().slice(0, 60);
  if (!clean) return null;
  const views = [{ name: clean, filters: savableFilters(model) }, ...readSavedViews(charityId).filter((v) => v.name !== clean)];
  return writeSavedViews(charityId, views) ? views.slice(0, MAX_VIEWS) : null;
}

export function removeView(charityId: string, name: string): SavedView[] {
  const views = readSavedViews(charityId).filter((v) => v.name !== name);
  writeSavedViews(charityId, views);
  return views;
}

// ── the file's books ──

/**
 * Every `action` the backend writes into a file's change book (`OrphanChange.action`; files.py, documents.py, media.py,
 * consents.py, monitoring.py, apps/orphans/workflow.py, visits.py). Their words:
 * `orphans.history.actions.<action>` (the locale test checks every one).
 */
export const HISTORY_ACTIONS = [
  "created", "updated", "status", "consent", "document", "document_file", "document_file_removed",
  "media_added", "media_removed", "visit", "wellbeing", "mother_remarried", "task", "goal",
] as const;

/** Book fields named by a group's own word list (`document.report_card` → the document type's name …). */
const FIELD_GROUPS: Record<string, string> = {
  identity: "orphans.identity.fields",
  health: "orphans.health.fields",
  document: "orphans.docTypes",
  media: "orphans.mediaKinds",
  consent: "orphans.consentPurposes",
  visit: "orphans.visits.kinds",
  task: "orphans.tasks.kinds",
  goal: "orphans.goals.areas",
};
/** The value list of a group's book fields (`visit.intake: done` → "Done"). */
const GROUP_VALUES: Record<string, string> = {
  visit: "orphans.visits.outcomes",
  task: "orphans.tasks.status",
  goal: "orphans.goals.statuses",
};
/** Book fields whose value is an event word (`wellbeing: recorded`, `consent.<purpose>: withdrawn`). */
const EVENT_FIELDS = new Set(["consent", "wellbeing"]);

const groupOf = (field: string) => (field.includes(".") ? field.split(".", 1)[0]! : "");

/** The i18n key naming a change-book field (`child.first_name`, `identity.id_number`, `document.report_card` …). */
export function changeFieldKey(field: string): string {
  const [group, name] = field.includes(".") ? (field.split(".", 2) as [string, string]) : ["", field];
  if (group === "child") return `orphans.fields.child_${name}`;
  if (group === "household") return `orphans.fields.household_${name}`;
  if (group && FIELD_GROUPS[group]) return `${FIELD_GROUPS[group]}.${name}`;
  return `orphans.fields.${field}`;
}

/** A book value in words: coded values translated, booleans as yes/no, empties as a dash. */
export function changeValueText(field: string, value: unknown, t: Translate): string {
  if (value === null || value === undefined || value === "" || (Array.isArray(value) && !value.length)) return "—";
  if (typeof value === "boolean") return t(value ? "common.yes" : "common.no");
  if (Array.isArray(value)) return value.map(String).join(", ");
  const choice = CHOICE_LABELS[field];
  if (choice && typeof value === "string" && choice.values.includes(value)) return t(`${choice.prefix}.${value}`);
  const group = groupOf(field);
  if (EVENT_FIELDS.has(field) || EVENT_FIELDS.has(group)) return t(`orphans.history.consentEvents.${String(value)}`);
  if (GROUP_VALUES[group]) return t(`${GROUP_VALUES[group]}.${String(value)}`);
  return String(value);
}

/** Care fields of a care-history entry that changed (before → after). */
export function careDiff(before: Record<string, unknown>, after: Record<string, unknown>): string[] {
  const keys = new Set([...Object.keys(before), ...Object.keys(after)]);
  return [...keys].filter((key) => JSON.stringify(before[key] ?? "") !== JSON.stringify(after[key] ?? ""));
}

/** A 403 that asks for the step-up first (identity and document opens). */
export function needsStepUp(err: unknown): boolean {
  const detail = (err as { detail?: unknown } | null)?.detail;
  return detail === "error.orphans.step_up_required";
}

/** `error.orphans.possible_duplicate` (create without `duplicates_confirmed`). */
export function isPossibleDuplicate(err: unknown): boolean {
  return (err as { detail?: unknown } | null)?.detail === "error.orphans.possible_duplicate";
}
