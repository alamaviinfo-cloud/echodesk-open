import { onBeforeUnmount, ref, watch } from "vue";
import type { BeneficiaryLookupItem, BeneficiaryLookupPage } from "~/types/quick";
import { fold } from "~/utils/fold";

/** "05xx 123 45 67" and "+90 5xx…" compare as the same number. */
export function phoneDigits(value: string): string {
  const digits = value.replace(/\D/g, "");
  return digits.startsWith("90") && digits.length === 12 ? `0${digits.slice(2)}` : digits;
}

function sameName(a: string, b: string): boolean {
  const norm = (s: string) => fold(s.trim().replace(/\s+/g, " "));
  return norm(a) === norm(b);
}

/**
 * Registration duplicate warning, like the desktop form: people already in the
 * registry with the same phone (only for roles that may search phones) or the
 * same full name. Best effort — a failed check never blocks the registration.
 */
export function useDuplicatePeople(source: () => { fullName: string; phone: string }) {
  const api = useApi();
  const charity = useCharity();
  const matches = ref<BeneficiaryLookupItem[]>([]);
  let timer: ReturnType<typeof setTimeout> | null = null;
  let seq = 0;

  async function lookup(q: string): Promise<BeneficiaryLookupItem[]> {
    const page = await api.get<BeneficiaryLookupPage>(
      `/charities/${charity.current.value?.id}/beneficiaries/lookup?${new URLSearchParams({ q, limit: "5" })}`,
    );
    return page.results;
  }

  async function check() {
    const mine = ++seq;
    const { fullName, phone } = source();
    const digits = phoneDigits(phone);
    const found = new Map<string, BeneficiaryLookupItem>();
    try {
      if (digits.length >= 7) {
        for (const row of await lookup(digits)) if (phoneDigits(row.phone) === digits) found.set(row.id, row);
      }
      if (fullName.trim().split(/\s+/).length >= 2) {
        for (const row of await lookup(fullName)) if (sameName(row.full_name, fullName)) found.set(row.id, row);
      }
    } catch {
      return; // best effort
    }
    if (mine === seq) matches.value = [...found.values()].slice(0, 3);
  }

  watch(source, () => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => void check(), 500);
  }, { deep: true });
  onBeforeUnmount(() => {
    if (timer) clearTimeout(timer);
  });

  /** Forgets the hints and any check still out (a charity switch: they belong to the other organization). */
  function clear() {
    seq++;
    if (timer) clearTimeout(timer);
    matches.value = [];
  }

  return { matches, check, clear };
}
