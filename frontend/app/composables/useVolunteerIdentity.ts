import { computed, ref } from "vue";
import type { VolunteerAge } from "~/types/volunteerIdentity";

type LoadState = "idle" | "loading" | "ready" | "error";

/**
 * A volunteer's staff-verified date of birth: reading the age needs `volunteers.view`, verifying it
 * `volunteers.verify_dob`.
 */
export function useVolunteerIdentity(charityId: () => string, volunteerId: () => string) {
  const api = useApi();
  const charity = useCharity();

  const canVerify = computed(() => charity.hasPermission("volunteers.verify_dob"));
  // The date itself is personal data: shown to the people who verify it or see sensitive fields.
  const canSeeDob = computed(() => canVerify.value || charity.hasPermission("volunteers.view_sensitive"));

  const age = ref<VolunteerAge | null>(null);
  const state = ref<LoadState>("idle");
  const error = ref("");

  const base = () => `/charities/${charityId()}/volunteers/${volunteerId()}`;

  async function load() {
    state.value = "loading";
    try {
      age.value = await api.get<VolunteerAge>(`${base()}/age`);
      state.value = "ready";
    } catch (err) {
      error.value = api.resolveError(err);
      state.value = "error";
    }
  }

  async function verifyDob(dateOfBirth: string) {
    age.value = await api.post<VolunteerAge>(`${base()}/date-of-birth/verify`, { date_of_birth: dateOfBirth });
  }

  async function clearVerification() {
    age.value = await api.delete<VolunteerAge>(`${base()}/date-of-birth/verify`);
  }

  return { age, state, error, canVerify, canSeeDob, load, verifyDob, clearVerification };
}

export type VolunteerIdentity = ReturnType<typeof useVolunteerIdentity>;
