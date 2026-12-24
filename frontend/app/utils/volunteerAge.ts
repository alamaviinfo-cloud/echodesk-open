import { toIsoDate } from "~/utils/date";

/** Nobody under 18 becomes a volunteer (backend `apps.volunteers.minors.MINIMUM_VOLUNTEER_AGE`). */
export const MINIMUM_VOLUNTEER_AGE = 18;
/** The backend's refusal of an under-18 date of birth (400, on every registration path). */
export const UNDER_MINIMUM_AGE = "error.volunteers.under_minimum_age";

/**
 * The latest date of birth of someone who is 18 on `today` (local calendar), counted as the backend counts
 * (`minors.age_on`): on 29 February the birthday of a common year is the 28th.
 */
export function latestAdultBirthDate(today: Date = new Date()): string {
  const year = today.getFullYear() - MINIMUM_VOLUNTEER_AGE;
  const month = today.getMonth();
  const lastDay = new Date(year, month + 1, 0).getDate();
  return toIsoDate(new Date(year, month, Math.min(today.getDate(), lastDay)));
}

/** A stated "YYYY-MM-DD" date of birth under 18 on `today`; no date is no refusal (age is unknown). */
export function isUnderMinimumAge(dateOfBirth: string | null | undefined, today: Date = new Date()): boolean {
  return !!dateOfBirth && dateOfBirth.slice(0, 10) > latestAdultBirthDate(today);
}
