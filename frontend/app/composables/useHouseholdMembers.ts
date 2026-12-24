import { computed, ref, watch, type Ref } from "vue";
import type { BeneficiaryHousehold } from "~/types";
import type { ExistingMember } from "~/components/assessments/AssessmentRosterRow.vue";
import { householdLabel } from "~/utils/assessments/form";

/**
 * A registry household's label and people, for the roster's "registered person" choice and the review candidates'
 * names. Read through the beneficiaries module (`GET /households/{id}`), so only for people who may view the
 * registry; without it the lists stay empty (the server still matches roster rows by name).
 */
export function useHouseholdMembers(householdId: Ref<string | null | undefined>) {
  const api = useApi();
  const charity = useCharity();
  const modules = useModules();
  const household = ref<BeneficiaryHousehold | null>(null);
  const allowed = computed(
    () => modules.hasModule("beneficiaries") && charity.hasPermission("beneficiaries.view"),
  );
  let seq = 0;

  async function load() {
    const id = householdId.value;
    const mine = ++seq;
    household.value = null;
    if (!id || !allowed.value || !charity.current.value?.id) return;
    try {
      const found = await api.get<BeneficiaryHousehold>(`/charities/${charity.current.value.id}/households/${id}`);
      if (mine === seq) household.value = found;
    } catch {
      // No registry access or gone: the form works without the names.
    }
  }
  watch([householdId, allowed], load, { immediate: true });

  const members = computed<ExistingMember[]>(() =>
    (household.value?.members ?? []).map((m) => ({
      id: m.id,
      name: [m.full_name || `${m.first_name} ${m.last_name}`.trim(), m.date_of_birth ? m.date_of_birth.slice(0, 4) : ""].filter(Boolean).join(" · "),
    })),
  );
  const label = computed(() => (household.value ? householdLabel(household.value) : ""));
  const nameOf = (beneficiaryId: string) => members.value.find((m) => m.id === beneficiaryId)?.name ?? "";

  return { household, members, label, allowed, nameOf, reload: load };
}
