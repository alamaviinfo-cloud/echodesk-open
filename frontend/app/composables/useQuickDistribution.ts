import { computed, toRef } from "vue";
import type { Beneficiary } from "~/types";
import type { BeneficiaryLookupItem } from "~/types/quick";
import { emptyAid, type QuickAidDraft } from "~/utils/quickAid";
import { useQuickFlow } from "~/composables/useQuickFlow";
import { useDistributionSave } from "~/composables/useDistributionSave";
import { useCharitySwitches } from "~/composables/useCharitySwitches";
import { haptic } from "~/utils/haptics";

export const DISTRIBUTION_STEPS = ["person", "aid", "sign", "done"] as const;
export type DistributionStep = (typeof DISTRIBUTION_STEPS)[number];

export interface DistributionFlowState {
  query: string;
  person: BeneficiaryLookupItem | null;
  aid: QuickAidDraft;
  idVerified: boolean;
  /** Saved distribution whose signature upload still has to succeed. */
  createdId: string | null;
  /** The distribution the done screen shows, kept so it can be undone there. */
  savedId: string | null;
  /** The aid type came over from the previous person. */
  carried: boolean;
}

/** A just-registered person (from `/quick/beneficiary`) as a search hit. */
export function personFromBeneficiary(b: Beneficiary): BeneficiaryLookupItem {
  return {
    id: b.id, code: b.code, full_name: b.full_name, age: b.age, gender: b.gender, status: b.status,
    phone: b.phone, sensitive_hidden: b.sensitive_hidden, household_id: b.household_id, household_code: "",
    household_head_name: "", household_member_count: null,
    last_aid_at: null, last_aid_type: "",
  };
}

/** `/quick/distribution`: find the person → what is given → signature → done. */
export function useQuickDistribution() {
  const { t } = useI18n();
  const api = useApi();
  const charity = useCharity();
  const switches = useCharitySwitches();
  const fmt = useFormat();
  const toast = useToast();
  const dialog = useConfirm();
  const flow = useQuickFlow<DistributionFlowState, DistributionStep>({
    key: "distribution",
    steps: DISTRIBUTION_STEPS,
    initial: () => ({ query: "", person: null, aid: emptyAid(), idVerified: true, createdId: null, savedId: null, carried: false }),
    isDirty: (state, step) => (step === "aid" || step === "sign") && !!state.person,
  });
  const { state } = flow;
  const saver = useDistributionSave(toRef(state, "createdId"));
  const currencyCode = computed(() => charity.current.value?.base_currency_code ?? null);

  const aidSummary = computed(() => {
    const { quantity, unit, aidType } = state.aid;
    const type = t(`beneficiaries.aid_${aidType}`);
    return unit.trim() ? `${fmt.number(quantity)} ${unit.trim()} · ${type}` : `${fmt.number(quantity)} × ${type}`;
  });

  function selectPerson(person: BeneficiaryLookupItem) {
    state.person = person;
    haptic("tap");
    flow.goTo("aid");
  }

  /** `?beneficiary=<id>`: arriving from the registration flow with the new person. */
  async function preselect(beneficiaryId: string) {
    const moved = switches.mark();
    try {
      const b = await api.get<Beneficiary>(`/charities/${charity.current.value?.id}/beneficiaries/${beneficiaryId}`);
      if (!moved()) selectPerson(personFromBeneficiary(b));
    } catch (err) {
      if (!moved()) toast.error(api.resolveError(err));
    }
  }

  async function save(blob: Blob | null, allowUnsigned: boolean) {
    if (!state.person) return;
    const input = { beneficiaryId: state.person.id, aid: state.aid, idVerified: state.idVerified, currencyCode: currencyCode.value };
    if (!(await saver.save(input, blob, allowUnsigned))) return;
    state.savedId = state.createdId;
    state.createdId = null;
    haptic("success");
    flow.goTo("done");
  }

  /** Leaving the signature screen after the record was saved: it stays, without a signature. */
  function leaveSignature() {
    if (!state.createdId) return flow.back();
    state.savedId = state.createdId;
    state.createdId = null;
    toast.error(t("beneficiaries.signatureUploadFailed"));
    flow.goTo("done");
  }

  // A hand-over recorded for the wrong person or aid is taken back on the spot (who may delete distributions), and
  // the person's aid step opens again to correct it.
  const canUndo = computed(() => !!state.savedId && charity.hasPermission("beneficiaries.delete"));

  async function undo() {
    const id = state.savedId;
    const at = `/charities/${charity.current.value?.id}/distributions/${id}`;
    const moved = switches.mark();
    if (!id || !(await dialog.confirm({ message: t("quick.distribution.undoConfirm"), confirmText: t("common.undo"), danger: true }))) return;
    if (moved()) return;
    try {
      await api.delete(at);
      toast.success(t("quick.distribution.undone"));
      if (moved()) return; // tenant: the flow restarted in the other organization; nothing to reopen there
      state.savedId = null;
      flow.goTo("aid");
    } catch (err) {
      if (!moved()) toast.error(api.resolveError(err));
    }
  }

  /** One more person: the same aid type. */
  function nextPerson() {
    const { aidType, unit } = state.aid;
    flow.reset({ aid: { ...emptyAid(), aidType, unit }, carried: true });
  }

  /** What the next person gets unless changed. */
  const carriedSummary = computed(() => (state.carried ? t(`beneficiaries.aid_${state.aid.aidType}`) : ""));

  return {
    flow, state, saver, currencyCode, aidSummary, carriedSummary, canUndo,
    selectPerson, preselect, save, leaveSignature, undo, nextPerson,
  };
}
