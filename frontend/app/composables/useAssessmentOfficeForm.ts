import { onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import type { AssessmentRound } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { canMakeNewVersion, emptyForm, formFromDetail, type FormErrors } from "~/utils/assessments/form";

export type OfficeFormStatus = "loading" | "ready" | "blocked" | "stale" | "error";

/**
 * The office form's state (`/assessments/new`): the rounds, the form (a new assessment, `household` preselected, or a
 * new version of `basedOn`) and whether it can open. Tenant: the
 * form belongs to the charity it was opened in. A switch empties it in the same tick and voids reads still out (also
 * on unmount); it is read again for the new charity in the normal flush, where another charity's `basedOn` is the
 * error state in place (never a navigation) and the `household` link is not applied again. `mark()` at the start of a
 * request returns `moved()`, true once a switch happened since.
 */
export function useAssessmentOfficeForm(basedOn: string, household: string) {
  const charity = useCharity();
  const assessments = useAssessmentsApi();
  const state = reactive(emptyForm());
  const rounds = ref<AssessmentRound[]>([]);
  const errors = ref<FormErrors>({});
  const status = ref<OfficeFormStatus>("loading");
  const loadError = ref("");
  const latestId = ref("");
  const snapshot = ref("");
  let switches = 0;
  let householdLink = household;
  const mark = () => {
    const at = switches;
    return () => at !== switches;
  };

  onBeforeUnmount(() => switches++);
  watch(() => charity.current.value?.id, (now, before) => {
    if (!now || !before || now === before) return;
    switches++;
    householdLink = "";
    Object.assign(state, emptyForm());
    [rounds.value, errors.value, status.value, latestId.value] = [[], {}, "loading", ""];
  }, { flush: "sync" });
  watch(() => charity.current.value?.id, (now, before) => void (now && before && now !== before && load()));

  async function load() {
    const moved = mark();
    status.value = "loading";
    try {
      const found = await assessments.rounds();
      if (moved()) return;
      rounds.value = found;
      if (basedOn) {
        const detail = await assessments.get(basedOn);
        if (moved()) return;
        latestId.value = detail.versions?.find((v) => v.is_latest)?.id ?? "";
        if (!canMakeNewVersion(detail)) return void (status.value = "blocked");
        if (!detail.is_latest) return void (status.value = "stale");
        Object.assign(state, formFromDetail(detail));
      } else {
        if (householdLink) state.household = { ...state.household, mode: "existing", id: householdLink };
        const open = rounds.value.filter((r) => r.status === "active");
        if (open.length === 1) state.round_id = open[0]!.id;
      }
      snapshot.value = JSON.stringify(state);
      status.value = "ready";
    } catch (err) {
      if (moved()) return;
      loadError.value = assessments.resolveError(err);
      status.value = "error";
    }
  }
  onMounted(load);

  return { state, rounds, errors, status, loadError, latestId, snapshot, load, mark };
}
