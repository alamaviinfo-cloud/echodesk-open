import { ref, watch } from "vue";
import type { Distribution } from "~/types";
import type { QuickAidDraft } from "~/utils/quickAid";
import { todayIso } from "~/utils/date";
import { haptic } from "~/utils/haptics";
import { useCharitySwitches } from "~/composables/useCharitySwitches";

export interface DistributionSaveInput {
  /** Exactly one of the two: who received it (a person, or a household on the desktop form). */
  beneficiaryId: string | null;
  householdId?: string | null;
  /** Hand-over day; today when left out (the quick flow records on the spot). */
  distributedAt?: string;
  aid: QuickAidDraft;
  idVerified: boolean;
  currencyCode?: string | null;
}

/**
 * Saves a hand-over, for the quick flow and the desktop "Add distribution" form alike: the record
 * first, then the signature. When only the signature upload fails the record
 * id is kept (`createdId`), so a retry uploads just the signature and never
 * creates a second distribution.
 */
export function useDistributionSave(createdId: { value: string | null }) {
  const { t } = useI18n();
  const api = useApi();
  const toast = useToast();
  const charity = useCharity();
  const saving = ref(false);
  const signatureError = ref("");
  const switches = useCharitySwitches();

  const base = () => `/charities/${charity.current.value?.id}/distributions`;

  async function create(at: string, input: DistributionSaveInput): Promise<string> {
    const { aid } = input;
    const hasValue = !!aid.value && Number(aid.value) > 0;
    const created = await api.post<Distribution>(at, {
      beneficiary_id: input.beneficiaryId || null,
      household_id: input.beneficiaryId ? null : input.householdId || null,
      aid_type: aid.aidType,
      description: "",
      quantity: aid.quantity || 1,
      unit: aid.unit.trim(),
      value: hasValue ? Number(aid.value) : null,
      ...(hasValue && input.currencyCode ? { currency_code: input.currencyCode } : {}),
      distributed_at: input.distributedAt || todayIso(),
      id_verified: input.idVerified,
      notes: aid.note.trim(),
    });
    return created.id;
  }

  async function uploadSignature(at: string, distributionId: string, blob: Blob) {
    const body = new FormData();
    body.append("file", blob, blob instanceof File ? blob.name : "signature.png");
    await api.postFile<Distribution>(`${at}/${distributionId}/signature`, body);
  }

  /**
   * The hand-over was recorded in the organization the save started in, but the person switched meanwhile: its
   * signature still goes there, the person hears it in one line, and nothing is written into the new flow.
   */
  async function finishElsewhere(at: string, id: string, blob: Blob | null): Promise<false> {
    try {
      if (blob) await uploadSignature(at, id, blob);
      toast.success(t("quick.cam.savedBefore"));
    } catch {
      toast.error(t("beneficiaries.signatureUploadFailed"));
    } finally {
      saving.value = false;
    }
    return false;
  }

  // A switch also forgets a signature warning of the flow before.
  watch(() => charity.current.value?.id, (id, before) => {
    if (before && id !== before) signatureError.value = "";
  }, { flush: "sync" });

  /** allowUnsigned: the person chose to record the hand-over without a signature. True when everything is stored. */
  async function save(input: DistributionSaveInput, blob: Blob | null, allowUnsigned: boolean): Promise<boolean> {
    if (saving.value) return false;
    if (!blob && !allowUnsigned) {
      signatureError.value = t("beneficiaries.signatureRequired");
      haptic("error");
      return false;
    }
    saving.value = true;
    // Tenant: the hand-over and its signature go to the organization the save started in; when the
    // organization changed meanwhile the flow has started over (`useQuickFlow`), so the answer is not written into it.
    const at = base();
    const moved = switches.mark();
    try {
      const id = createdId.value || (await create(at, input));
      if (moved()) return await finishElsewhere(at, id, blob);
      createdId.value = id;
    } catch (err) {
      saving.value = false;
      if (moved()) return false;
      toast.error(api.resolveError(err));
      haptic("error");
      return false;
    }
    try {
      if (blob) await uploadSignature(at, createdId.value, blob);
      if (!moved()) return true;
      toast.success(t("quick.cam.savedBefore"));
      return false;
    } catch {
      toast.error(t("beneficiaries.signatureUploadFailed")); // also after a switch: the record it belongs to is kept
      if (!moved()) haptic("error");
      return false;
    } finally {
      saving.value = false;
    }
  }

  return { saving, signatureError, save };
}
