import { clearFormDrafts } from "~/composables/useFormShell";
import { wipeSurveyDbs } from "~/utils/surveys/surveyDb";

/** Per-person caches (key → empty value) that must not show the previous person's data. */
const PERSONAL_STATE: Record<string, () => unknown> = {
  "auth:user": () => null,
  "charity:mine": () => null,
  "myTasks:counts": () => null,
  "myTasks:countsAt": () => 0,
  "myTasks:countsCharity": () => null,
  "notifications:unread": () => 0,
};

/**
 * One sign-out path for every layout: tokens, organization context and cached personal data. `auth.logout()` ends the
 * browser session on the server (refresh cookie) and in every open tab.
 */
export function useSignOut() {
  const auth = useAuth();
  const charity = useCharity();
  const personal = Object.entries(PERSONAL_STATE).map(([key, empty]) => ({ state: useState(key, empty), empty }));

  return async function signOut() {
    await auth.logout();
    charity.clear();
    for (const { state, empty } of personal) state.value = empty();
    // A deliberate sign-out takes the unsent survey responses too (the collect page warns about them first).
    await wipeSurveyDbs();
    // Half-filled long forms kept on this device leave with the person as well.
    clearFormDrafts();
    await navigateTo("/auth/login");
  };
}
