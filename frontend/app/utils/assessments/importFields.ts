import { ALL_FIELDS } from "~/utils/assessments/choices";

/**
 * Words of the table import: the backend's field keys (`api/assessments/import_fields.py`) and the codes of a
 * row's errors and warnings (`api/assessments/importing.py`). A key that is a form field uses the form's label.
 */
const FORM_KEYS = new Set<string>(ALL_FIELDS.map((def) => def.key));

/** Keys an import has that the form does not (the household block and the roster columns). */
export const IMPORT_ONLY_KEYS = [
  "household_ref", "phone", "address", "community", "district",
  "member_name", "member_birth_year", "member_gender", "member_relation", "member_school_work", "member_needs",
] as const;

/** Every code a household row of the preview or the commit can carry. */
export const IMPORT_ROW_CODES = [
  "required", "invalid_number", "invalid_date", "invalid_yes_no", "invalid_choice", "conflicting_value", "already_imported",
  "existing_household_code", "existing_household_head_phone", "head_required", "duplicate_in_file", "invalid",
  "round_not_found", "round_closed", "household_not_found", "household_required", "member_name_required",
  "invalid_birth_year", "invalid_dates", "invalid_location", "member_not_in_household", "stale_version",
  "possible_duplicate_household", "special_needs_consent",
] as const;

export function importFieldLabelKey(key: string): string | null {
  if (FORM_KEYS.has(key)) return `assessments.fields.${key}`;
  if ((IMPORT_ONLY_KEYS as readonly string[]).includes(key)) return `assessments.import.fields.${key}`;
  return null;
}

/** A row problem's code as a message key; an unknown code reads as the general "invalid". */
export const importCodeKey = (code: string) =>
  `assessments.import.codes.${(IMPORT_ROW_CODES as readonly string[]).includes(code) ? code : "invalid"}`;

/** Rollback blockers come as Django model labels ("beneficiaries.BeneficiaryEnrollment"): a word when we have one. */
export const BLOCKER_KINDS = [
  "beneficiaryenrollment", "distribution", "beneficiaryfeedback", "beneficiarynote", "householdassessment", "assessmentmember",
  "beneficiary", "beneficiaryhousehold", "surveyresponse", "assessmentaccesslog", "beneficiarystatuslog",
  // "history.ChangeLog": the imported records were changed later (their change history outside the import).
  "changelog",
] as const;

export function blockerKey(label: string): string | null {
  const kind = (label.split(".").pop() ?? "").toLowerCase();
  return (BLOCKER_KINDS as readonly string[]).includes(kind) ? `assessments.import.blockers.${kind}` : null;
}
