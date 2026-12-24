/** A volunteer's age and who checked the birth date (backend `api/volunteers/age_routes.py`). */

export type AgeStatus = "adult" | "minor" | "unverified";

export interface VolunteerAge {
  date_of_birth: string | null;
  dob_verified_at: string | null;
  dob_verified_by_name: string;
  age_status: AgeStatus;
}
