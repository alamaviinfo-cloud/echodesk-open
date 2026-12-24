/** Types of the quick field flows (`/quick/*`). */

/** `GET /beneficiaries/lookup` row: who, which household, when they last got aid. */
export interface BeneficiaryLookupItem {
  id: string;
  code: string;
  full_name: string;
  age: number | null;
  gender: string;
  status: string;
  /** "" when hidden (`sensitive_hidden`) or unknown. */
  phone: string;
  household_id: string | null;
  household_code: string;
  household_head_name: string;
  household_member_count: number | null;
  /** Latest distributed aid to the person or their household (ISO date). */
  last_aid_at: string | null;
  last_aid_type: string;
  sensitive_hidden?: boolean;
}

export interface BeneficiaryLookupPage {
  count: number;
  results: BeneficiaryLookupItem[];
}
