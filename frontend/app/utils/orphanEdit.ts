import type { OrphanDetail, OrphanUpdateInput } from "~/types/orphans";

/**
 * Editing a file one group at a time (the detail page's edit windows): the group's fields are copied into a
 * form, and only what changed goes to `PATCH …/orphans/{id}` (backend `files.update_sync`: a sent `null` clears a
 * nullable field, an unsent one stays). Identity and health have their own forms (`OrphanIdentityPanel`,
 * `OrphanHealthTab`): their values never come with the file.
 */

export type EditGroup = "child" | "programme" | "parents" | "care" | "education" | "personal";

const PARENT = (p: "father" | "mother") =>
  [`${p}_name`, `${p}_status`, `${p}_status_date`, `${p}_cause`, `${p}_evidence`, `${p}_verification`] as const;

export const EDIT_GROUPS: Record<EditGroup, readonly string[]> = {
  child: ["child.first_name", "child.last_name", "child.gender", "child.date_of_birth", "birth_date_estimated", "mother_tongue", "languages"],
  programme: ["intake_date", "responsible_worker_id", "next_visit_date", "planned_exit_date", "planned_exit_route", "on_waiting_list", "legacy_code", "source_partner", "source_period"],
  parents: [...PARENT("father"), ...PARENT("mother")],
  care: ["lives_with", "caregiver_name", "caregiver_relation", "caregiver_birth_year", "caregiver_phone", "caregiver_work", "legal_representative"],
  education: ["attends_school", "not_attending_reason", "school_type", "grade", "attendance", "performance", "extra_courses", "school_costs", "teacher_note"],
  personal: ["hobbies", "favourite_subjects", "dream", "talents", "own_words"],
};

/** Fields that are a date or a number on the server: an empty input means `null`, never "". */
const NULLABLE = new Set([
  "child.date_of_birth", "intake_date", "next_visit_date", "planned_exit_date", "father_status_date", "mother_status_date",
  "caregiver_birth_year", "responsible_worker_id", "attends_school",
]);

export type EditForm = Record<string, unknown>;

/** The value a form field starts from (the detail names the child's fields apart). */
function current(orphan: OrphanDetail, field: string): unknown {
  switch (field) {
    case "child.first_name": return orphan.first_name;
    case "child.last_name": return orphan.last_name;
    case "child.gender": return orphan.gender;
    case "child.date_of_birth": return orphan.birth_date;
    case "responsible_worker_id": return orphan.responsible_worker?.id ?? null;
    default: return (orphan as unknown as Record<string, unknown>)[field];
  }
}

/** A fresh form for one group (arrays copied, so typing never touches the shown file). */
export function editForm(orphan: OrphanDetail, group: EditGroup): EditForm {
  return Object.fromEntries(EDIT_GROUPS[group].map((field) => {
    const value = current(orphan, field);
    return [field, Array.isArray(value) ? [...value] : value ?? (NULLABLE.has(field) ? null : "")];
  }));
}

function normalized(field: string, value: unknown): unknown {
  if (typeof value === "string") {
    const text = value.trim();
    return text === "" && NULLABLE.has(field) ? null : text;
  }
  return value ?? (NULLABLE.has(field) ? null : "");
}

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/**
 * The PATCH body for what changed in a group's form. The child's own fields travel as `child` and always carry the
 * first name.
 */
export function editPatch(orphan: OrphanDetail, group: EditGroup, form: EditForm): OrphanUpdateInput {
  const body: Record<string, unknown> = {};
  const child: Record<string, unknown> = {};
  for (const field of EDIT_GROUPS[group]) {
    const before = normalized(field, current(orphan, field));
    const after = normalized(field, form[field]);
    if (same(before, after)) continue;
    if (field.startsWith("child.")) child[field.slice(6)] = after;
    else body[field] = after;
  }
  if (Object.keys(child).length) {
    body.child = { first_name: normalized("child.first_name", form["child.first_name"]), ...child };
  }
  return body as OrphanUpdateInput;
}

/** True when a care field changed: the window then asks why (kept in the care history). */
export function careChanged(patch: OrphanUpdateInput): boolean {
  return EDIT_GROUPS.care.some((field) => field in patch);
}

// ── identity and health (opened apart, written apart) ──

export const IDENTITY_FIELDS = ["name_native", "birthplace", "nationality", "id_document_type", "id_number", "school_name"] as const;
/** The server's length limits (schemas.IdentityIn). */
export const IDENTITY_MAX: Record<(typeof IDENTITY_FIELDS)[number], number> = {
  name_native: 200, birthplace: 200, nationality: 100, id_document_type: 40, id_number: 40, school_name: 200,
};

/** Changed identity values only; "" clears a value (the server ignores `null` there). */
export function identityPatch(shown: Partial<Record<string, unknown>>, form: Partial<Record<string, unknown>>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const key of IDENTITY_FIELDS) {
    const after = String(form[key] ?? "").trim();
    if (after !== String(shown[key] ?? "").trim()) out[key] = after;
  }
  return out;
}

export const HEALTH_TEXT_FIELDS = ["chronic_illness", "medication", "psychosocial_note", "referrals", "caregiver_health"] as const;
export const HEALTH_CHOICE_FIELDS = ["general_health", "vaccination"] as const;

/**
 * Changed health values. Text and choices clear with ""; the server keeps a number or a date it is sent `null` for,
 * so those can be changed but not emptied here.
 */
export function healthPatch(shown: Record<string, unknown>, form: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const key of [...HEALTH_TEXT_FIELDS, ...HEALTH_CHOICE_FIELDS]) {
    const after = String(form[key] ?? "").trim();
    if (after !== String(shown[key] ?? "").trim()) out[key] = after;
  }
  for (const key of ["height_cm", "weight_kg", "last_checkup"] as const) {
    const raw = form[key];
    const after = raw === "" || raw === null || raw === undefined ? null : key === "last_checkup" ? String(raw) : Number(raw);
    if (after !== null && !(typeof after === "number" && !Number.isFinite(after)) && String(after) !== String(shown[key] ?? "")) out[key] = after;
  }
  const before = (shown.functioning ?? {}) as Record<string, string>;
  const after = Object.fromEntries(Object.entries((form.functioning ?? {}) as Record<string, string>).filter(([, level]) => !!level));
  if (JSON.stringify(Object.entries(before).sort()) !== JSON.stringify(Object.entries(after).sort())) out.functioning = after;
  return out;
}
