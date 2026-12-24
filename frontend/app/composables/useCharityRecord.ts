import { computed, onBeforeUnmount, ref, watch, type Ref } from "vue";
import type { ApiError } from "~/types";

export type CharityRecordState = "loading" | "ready" | "error";

export interface CharityRecordOptions<T> {
  /** Reads the page's record in the given charity (the id comes in, so a late answer can never pick another). */
  read: (charityId: string) => Promise<T>;
  /** Runs in the same tick as a charity switch: the page closes its forms and menus. */
  onSwitch?: () => void;
  /** A failed read the page itself started (never one a switch started): true when handled (e.g. it navigated). */
  onMissing?: (err: ApiError) => boolean;
}

/**
 * Tenant: the one record of a record page, held to the
 * charity it was read in. A switch drops the record and runs `onSwitch` in the same tick (`flush: "sync"`) and voids
 * every read and action still out; the new charity's read runs in the normal flush (after `useCharity` set the
 * permissions). A read a switch started never navigates (the switch may be a `?charity=`
 * link leaving the page): another charity's id is the error state in place. `mark()` at an action's start returns
 * `owned()`, false once a switch (or unmount) happened since, so a late answer is dropped.
 */
export function useCharityRecord<T>(options: CharityRecordOptions<T>) {
  const api = useApi();
  const charity = useCharity();
  const charityId = computed(() => charity.current.value?.id ?? "");
  const record = ref<T | null>(null) as Ref<T | null>;
  const state = ref<CharityRecordState>("loading");
  const error = ref("");
  /** True while a read is out (the first one and every reload). */
  const busy = ref(true);
  let ticket = 0;
  let reads = 0;
  let switched = false;

  onBeforeUnmount(() => ticket++);
  watch(charityId, (id, before) => {
    if (!before || id === before) return;
    ticket++;
    switched = true;
    [record.value, state.value, error.value, busy.value] = [null, "loading", "", true];
    options.onSwitch?.();
  }, { flush: "sync" });
  watch(charityId, (id) => { if (id) void load(); }, { immediate: true });

  async function load() {
    const id = charityId.value;
    if (!id) return;
    const [at, read, afterSwitch] = [ticket, ++reads, switched];
    switched = false;
    busy.value = true;
    try {
      const answer = await options.read(id);
      if (at !== ticket || read !== reads) return;
      [record.value, state.value] = [answer, "ready"];
    } catch (err) {
      if (at !== ticket || read !== reads) return;
      if (!afterSwitch && options.onMissing?.(err as ApiError)) return;
      [error.value, state.value] = [api.resolveError(err), "error"];
    } finally {
      if (at === ticket && read === reads) busy.value = false;
    }
  }

  function mark(): () => boolean {
    const at = ticket;
    return () => at === ticket;
  }

  return { charityId, record, state, error, busy, load, mark };
}
