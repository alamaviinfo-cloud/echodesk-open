import type { FilterModel, FilterValue } from "~/utils/filterBar";

/**
 * The applications inbox's extra filters, as `UiFilterBar` model keys in the URL and the API's query names
 * (backend `api/applications/routes.py` `_filters`). Answer filters (gender, interest, NGO experience, age) need
 * `kind=volunteer`; the age filter also the right to see birth dates (else the server answers 403). The CSV export
 * takes the same filters.
 */

export const INBOX_FILTER_KEYS = ["form", "from", "to", "language", "docs", "gender", "interest", "ngo", "age"] as const;
/** Keys that read a volunteer form's answers. */
export const VOLUNTEER_ANSWER_KEYS = ["gender", "interest", "ngo", "age"] as const;
/** Age bands offered ("65-" = 65 and over). */
export const AGE_RANGES = ["18-24", "25-34", "35-44", "45-54", "55-64", "65-"] as const;
export const GENDER_CODES = ["female", "male", "other", "prefer_not_to_say"] as const;

const one = (value: FilterValue | undefined) => (Array.isArray(value) ? value[0] : value) ?? "";

export function ageBounds(range: string): { min: number | null; max: number | null } {
  const [from, to] = range.split("-");
  const num = (text: string | undefined) => (text && /^\d+$/.test(text) ? Number(text) : null);
  return { min: num(from), max: num(to) };
}

/** Whether the model holds an answer filter (it needs `kind=volunteer`). */
export function hasVolunteerAnswerFilter(model: FilterModel): boolean {
  return VOLUNTEER_ANSWER_KEYS.some((key) => !!one(model[key]));
}

/**
 * The API query for the model. Answer filters and the form only go out for volunteer applications (`volunteer`).
 */
export function inboxFilterParams(model: FilterModel, volunteer: boolean): [string, string][] {
  const out: [string, string][] = [];
  const add = (name: string, value: string) => {
    if (value) out.push([name, value]);
  };
  add("submitted_from", one(model.from));
  add("submitted_to", one(model.to));
  add("language", one(model.language));
  if (one(model.docs)) add("documents_requested", "true");
  if (!volunteer) return out;
  add("form_id", one(model.form));
  add("gender", one(model.gender));
  add("interest", one(model.interest));
  const ngo = one(model.ngo);
  if (ngo === "yes" || ngo === "no") add("ngo_experience", ngo === "yes" ? "true" : "false");
  const { min, max } = ageBounds(one(model.age));
  if (min !== null) add("age_min", String(min));
  if (max !== null) add("age_max", String(max));
  return out;
}
