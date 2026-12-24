import { computed, ref, watch } from "vue";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { noteError, reasonCodesFor, reasonError } from "~/utils/orphanWorkflow";

export type DecideMode = "approve" | "sendBack" | "decline";

/**
 * The decider's form of one four-eyes decision (`orphans.decide`, never the preparer: the server refuses that too),
 * used by the in-place `OrphanDecideInline`. A submitted file is accepted or
 * rejected (reject needs a coded reason; joining the waiting list is on by default for accept); a proposal is approved as it was
 * proposed. Sending back or not approving always says why. The decision goes to the address of the decision it was
 * opened for, in the charity open when it is sent; the pages unmount the form on a switch.
 */
export function useOrphanDecideForm(
  decision: () => OrphanDecision | null,
  mode: () => DecideMode | null,
  onDone: (answer: OrphanDecision) => void,
) {
  const { t } = useI18n();
  const api = useApi();
  const toast = useToast();
  const decisions = useOrphanDecisions();
  const target = ref<"active" | "not_eligible">("active");
  const reason = ref("");
  const note = ref("");
  const joinWaitingList = ref(true);
  const tried = ref(false);
  const busy = ref(false);

  const choosing = computed(() => mode() === "approve" && decision()?.kind === "accept_or_reject");
  watch(() => [decision()?.id, mode()], () => {
    target.value = "active";
    reason.value = "";
    note.value = "";
    joinWaitingList.value = true;
    tried.value = false;
  });

  const codes = computed(() => (choosing.value ? reasonCodesFor(target.value) : []));
  const problem = computed(() => {
    if (mode() === "sendBack" || mode() === "decline") return noteError(note.value);
    return choosing.value ? reasonError(target.value, { reason: reason.value, note: note.value }) : "";
  });
  const title = computed(() => {
    if (mode() === "sendBack") return t("orphans.decisions.titleSendBack");
    if (mode() === "decline") return t("orphans.decisions.titleDecline");
    return t(choosing.value ? "orphans.decisions.titleDecide" : "orphans.decisions.titleApprove");
  });
  const hint = computed(() => {
    if (mode() === "sendBack") return t("orphans.decisions.returnHint");
    if (mode() === "decline") return t("orphans.decisions.declineHint");
    return t("orphans.decisions.approveHint");
  });

  async function save() {
    const d = decision();
    const m = mode();
    if (!d || !m || busy.value) return;
    tried.value = true;
    if (problem.value) return;
    busy.value = true;
    try {
      let answer: OrphanDecision;
      if (m === "sendBack") answer = await decisions.sendBack(d.id, note.value.trim());
      else if (m === "decline") answer = await decisions.decline(d.id, note.value.trim());
      else if (choosing.value) {
        answer = await decisions.approve(d.id, {
          to_status: target.value, reason: reason.value, note: note.value.trim(), ...(target.value === "active" ? { join_waiting_list: joinWaitingList.value } : {}),
        });
      } else answer = await decisions.approve(d.id, { note: note.value.trim() });
      toast.success(t(m === "sendBack" ? "orphans.decisions.returned" : m === "decline" ? "orphans.decisions.declined" : "orphans.decisions.done"));
      onDone(answer);
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      busy.value = false;
    }
  }

  return { target, reason, note, joinWaitingList, tried, busy, choosing, codes, problem, title, hint, save };
}

export type OrphanDecideForm = ReturnType<typeof useOrphanDecideForm>;
