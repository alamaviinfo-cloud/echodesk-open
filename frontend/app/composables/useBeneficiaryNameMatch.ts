import { onBeforeUnmount, ref, watch } from "vue";
import type { BeneficiaryLookupItem } from "~/types/quick";
import { fold } from "~/utils/fold";

/** A person's name as compared for "already registered?": trimmed, single spaces, no accents or capitals. */
export function normalizePersonName(name: string): string {
  return fold(name.trim().replace(/\s+/g, " "));
}

/**
 * The add form's soft "same name" check: once both names are filled it asks the registry lookup (`/beneficiaries/lookup`,
 * every word must match, tenant-scoped by charity, same view permission and orphan shield as the list) and keeps the
 * first record whose full name is the same. A hint only: saving stays allowed. Only the newest answer counts, and only
 * while the charity and the typed name are still the ones asked about; `reset` forgets a pending one.
 */
export function useBeneficiaryNameMatch(source: {
  charityId: () => string;
  firstName: () => string;
  lastName: () => string;
  /** False in edit mode or while the form is closed. */
  enabled: () => boolean;
  debounceMs?: number;
}) {
  const api = useApi();
  const match = ref<BeneficiaryLookupItem | null>(null);
  let seq = 0;
  let timer: ReturnType<typeof setTimeout> | null = null;

  async function check(): Promise<void> {
    const [first, last] = [source.firstName().trim(), source.lastName().trim()];
    const mine = ++seq;
    if (!first || !last || !source.enabled()) {
      match.value = null;
      return;
    }
    const wanted = normalizePersonName(`${first} ${last}`);
    const charityId = source.charityId();
    const current = () => normalizePersonName(`${source.firstName()} ${source.lastName()}`);
    try {
      const res = await api.get<{ count: number; results: BeneficiaryLookupItem[] }>(
        `/charities/${charityId}/beneficiaries/lookup?${new URLSearchParams({ q: `${first} ${last}`, limit: "30" })}`,
      );
      if (mine !== seq || source.charityId() !== charityId || current() !== wanted) return;
      match.value = res.results.find((b) => normalizePersonName(b.full_name ?? "") === wanted) ?? null;
    } catch {
      // Best effort: no answer, no hint.
      if (mine === seq) match.value = null;
    }
  }

  function reset() {
    if (timer) clearTimeout(timer);
    seq++;
    match.value = null;
  }

  watch([source.firstName, source.lastName], () => {
    if (!source.enabled()) return;
    if (timer) clearTimeout(timer);
    // A hint for the name as it was is wrong for the name as it is: drop it and any answer still on its way.
    seq++;
    match.value = null;
    timer = setTimeout(() => void check(), source.debounceMs ?? 400);
  });
  onBeforeUnmount(() => {
    if (timer) clearTimeout(timer);
  });

  return { match, check, reset };
}
