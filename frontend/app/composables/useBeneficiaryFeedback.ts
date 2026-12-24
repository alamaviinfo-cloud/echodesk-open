import type { Ref } from "vue";
import type { BeneficiaryFeedbackItem } from "~/types";

export const FEEDBACK_TYPES = ["complaint", "suggestion", "appreciation", "question", "request"] as const;
export const FEEDBACK_CHANNELS = ["in_person", "phone", "form", "email", "other"] as const;
export const FEEDBACK_STATUSES = ["new", "in_review", "resolved", "closed"] as const;

/**
 * One beneficiary's feedback for the person's page tab: `GET …/feedback?beneficiary_id=` with the
 * type and status filters, and the delete. The error stays on screen with a retry.
 */
export function useBeneficiaryFeedback(charityId: Ref<string>, beneficiaryId: Ref<string>) {
  const api = useApi();
  const toast = useToast();

  const rows = ref<BeneficiaryFeedbackItem[]>([]);
  const loading = ref(true);
  const error = ref<string | null>(null);
  const typeFilter = ref("");
  const statusFilter = ref("");
  const filtered = computed(() => !!typeFilter.value || !!statusFilter.value);
  const base = computed(() => `/charities/${charityId.value}/feedback`);

  async function refresh() {
    loading.value = true;
    try {
      const params = new URLSearchParams({ beneficiary_id: beneficiaryId.value });
      if (typeFilter.value) params.set("type", typeFilter.value);
      if (statusFilter.value) params.set("status", statusFilter.value);
      const res = await api.get<{ count: number; results: BeneficiaryFeedbackItem[] }>(`${base.value}?${params}`);
      rows.value = res.results;
      error.value = null;
    } catch (e) {
      error.value = api.resolveError(e);
    } finally {
      loading.value = false;
    }
  }

  async function remove(id: string): Promise<boolean> {
    try {
      await api.delete(`${base.value}/${id}`);
      await refresh();
      return true;
    } catch (e) {
      toast.error(api.resolveError(e));
      return false;
    }
  }

  function clearFilters() {
    typeFilter.value = "";
    statusFilter.value = "";
  }

  watch([charityId, beneficiaryId, typeFilter, statusFilter], refresh, { immediate: true });

  return { rows, loading, error, typeFilter, statusFilter, filtered, refresh, remove, clearFilters };
}

/** Without the feedback/sensitive permission the server blanks who complained (and a sensitive item's content). */
export function feedbackRecipientHidden(f: BeneficiaryFeedbackItem) {
  return !!f.sensitive_hidden && !f.beneficiary_name && !f.household_code;
}
export function feedbackContentHidden(f: BeneficiaryFeedbackItem) {
  return !!f.sensitive_hidden && f.is_sensitive;
}
