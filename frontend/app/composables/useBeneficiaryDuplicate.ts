import { onBeforeUnmount, ref, watch } from "vue";
import type { Beneficiary } from "~/types";

/**
 * A new person's "already registered?" check on the phone and ID number: the first record with exactly the same value.
 * Best effort: a failed check never blocks the registration.
 */
export function useBeneficiaryDuplicate(form: { phone: string; national_id_number: string }, charityId: () => string | null | undefined) {
  const api = useApi();
  const duplicate = ref<Beneficiary | null>(null);
  let timer: ReturnType<typeof setTimeout> | null = null;
  let seq = 0;

  async function check() {
    const mine = ++seq;
    const id = charityId();
    const candidates = [form.phone.trim(), form.national_id_number.trim()].filter((value) => value.length >= 5);
    let found: Beneficiary | null = null;
    for (const value of candidates) {
      try {
        const page = await api.get<{ results: Beneficiary[] }>(`/charities/${id}/beneficiaries?q=${encodeURIComponent(value)}&limit=3`);
        found = page.results.find((b) => b.phone === value || b.national_id_number === value) ?? null;
      } catch {
        // best effort
      }
      if (found) break;
    }
    // Only the newest answer counts, and only while the same organization is open.
    if (mine === seq && charityId() === id) duplicate.value = found;
  }

  watch([() => form.phone, () => form.national_id_number, charityId], () => {
    if (timer) clearTimeout(timer);
    seq++;
    duplicate.value = null;
    if (charityId()) timer = setTimeout(() => void check(), 400);
  });
  onBeforeUnmount(() => {
    if (timer) clearTimeout(timer);
  });

  return { duplicate };
}
