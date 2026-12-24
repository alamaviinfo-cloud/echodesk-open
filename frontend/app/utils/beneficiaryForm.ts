import type { Beneficiary, BeneficiaryHousehold } from "~/types";
import { parseIsoDate } from "~/utils/date";

/**
 * The beneficiary and household forms' state, shared by the full page `/beneficiaries/new` and the
 * edit modals: one set of choices, one payload, one rule for what never goes into a draft.
 */
export const GENDERS = ["male", "female", "other"] as const;
export const MARITAL = ["single", "married", "widowed", "divorced"] as const;
export const DOC_TYPES = ["national_id", "passport", "temp_protection", "other"] as const;
export const VULNS = ["none", "orphan", "widow", "disabled", "elderly", "chronic", "single_parent", "unaccompanied_minor"] as const;
export const STATUSES = ["registered", "verified", "served", "inactive"] as const;
export const INCOME = ["none", "low", "medium", "high"] as const;
export const SHELTER = ["rented", "owned", "camp", "temporary", "with_relatives"] as const;

// Mirrors backend `apps/beneficiaries/sensitive.py` BENEFICIARY_FIELDS: never kept in a draft.
export const BENEFICIARY_SENSITIVE_FIELDS = ["national_id_number", "phone", "vulnerability", "disability_type", "notes"] as const;
// Mirrors backend HOUSEHOLD_FIELDS: blanked without `view_sensitive`, refused in a PATCH, never kept in a draft.
export const HOUSEHOLD_SENSITIVE_FIELDS = ["phone", "email", "address", "income_level", "notes"] as const;

/**
 * A save's answer as the page may show it: a record the server showed with its sensitive values hidden stays hidden
 *. The server redacts its PATCH answer too; this keeps the page right whatever an answer carries.
 */
export function keepHiddenBeneficiary(before: Beneficiary, answer: Beneficiary): Beneficiary {
  if (!before.sensitive_hidden) return answer;
  const blank = Object.fromEntries(BENEFICIARY_SENSITIVE_FIELDS.map((field) => [field, ""]));
  return { ...answer, ...blank, sensitive_hidden: true } as Beneficiary;
}

/**
 * `keepHiddenBeneficiary` for the household page: a household shown with its sensitive values hidden stays hidden. A
 * save answers without the members, so the members on screen stay.
 */
export function keepHiddenHousehold(before: BeneficiaryHousehold, answer: BeneficiaryHousehold): BeneficiaryHousehold {
  const kept = { ...answer, members: answer.members ?? before.members };
  if (!before.sensitive_hidden) return kept;
  const blank = Object.fromEntries(HOUSEHOLD_SENSITIVE_FIELDS.map((field) => [field, ""]));
  return { ...kept, ...blank, sensitive_hidden: true } as BeneficiaryHousehold;
}

export interface BeneficiaryFormState {
  first_name: string;
  last_name: string;
  gender: string;
  date_of_birth: string;
  community: string;
  vulnerability: string;
  disability_type: string;
  marital_status: string;
  language: string;
  national_id_number: string;
  document_type: string;
  phone: string;
  status: string;
  household_id: string;
  notes: string;
}

export interface HouseholdFormState {
  head_name: string;
  community: string;
  family_size: string;
  district: string;
  city: string;
  country: string;
  address: string;
  phone: string;
  income_level: string;
  shelter_type: string;
  female_headed: boolean;
  is_refugee: boolean;
}

export function beneficiaryFormFrom(b?: Beneficiary | null): BeneficiaryFormState {
  return {
    first_name: b?.first_name ?? "",
    last_name: b?.last_name ?? "",
    gender: b?.gender ?? "",
    date_of_birth: b?.date_of_birth ?? "",
    community: b?.community ?? "",
    vulnerability: b?.vulnerability || "none",
    disability_type: b?.disability_type ?? "",
    marital_status: b?.marital_status ?? "",
    language: b?.language ?? "",
    national_id_number: b?.national_id_number ?? "",
    document_type: b?.document_type ?? "",
    phone: b?.phone ?? "",
    status: b?.status ?? "registered",
    household_id: b?.household_id ?? "",
    notes: b?.notes ?? "",
  };
}

export function beneficiaryPayload(form: BeneficiaryFormState): Record<string, unknown> {
  return { ...form, date_of_birth: form.date_of_birth || null, household_id: form.household_id || null };
}

export function householdFormFrom(h?: BeneficiaryHousehold | null): HouseholdFormState {
  return {
    head_name: h?.head_name ?? "",
    community: h?.community ?? "",
    family_size: h?.family_size != null ? String(h.family_size) : "",
    district: h?.district ?? "",
    city: h?.city ?? "",
    country: h?.country ?? "",
    address: h?.address ?? "",
    phone: h?.phone ?? "",
    // Filled from the record: a save sends the whole form, so an empty start would blank both (hidden income level
    // comes back "" and is left out of the PATCH by the caller).
    income_level: h?.income_level ?? "",
    shelter_type: h?.shelter_type ?? "",
    female_headed: h?.female_headed ?? false,
    is_refugee: h?.is_refugee ?? false,
  };
}

export function householdPayload(form: HouseholdFormState): Record<string, unknown> {
  return { ...form, family_size: form.family_size ? Number(form.family_size) : null };
}

export { applyDraft, draftOf } from "~/utils/formDraft";

