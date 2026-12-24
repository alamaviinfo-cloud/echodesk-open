import { computed, getCurrentInstance, onBeforeUnmount, watch } from "vue";

export interface CharityReloadOptions {
  /** The active charity's id (e.g. `useNotes().charityId`), so the caller's own source and its test doubles decide. */
  charityId: () => string;
  /** Runs in the same tick as a switch (`flush: "sync"`): drop the old charity's rows, close forms and menus. */
  clear: () => void;
  /** Runs after the switch in the normal flush, once `useCharity` has set the new permissions. */
  reload: () => void;
}

/**
 * Tenant: a screen that keeps reading the active charity's data clears it
 * in the same tick as a charity switch and reads again in the normal flush. `mark()` at the start of a read returns
 * `owned()`, false once a switch (or unmount) happened since, so a late answer of the charity before is dropped, also
 * after A → B → A.
 */
export function useCharityReload(options: CharityReloadOptions) {
  const id = computed(() => options.charityId() ?? "");
  let ticket = 0;

  if (getCurrentInstance()) onBeforeUnmount(() => ticket++);
  watch(id, (next, before) => {
    if (!before || next === before) return;
    ticket++;
    options.clear();
  }, { flush: "sync" });
  watch(id, (next, before) => {
    if (before && next && next !== before) options.reload();
  });

  function mark(): () => boolean {
    const at = ticket;
    return () => at === ticket;
  }

  return { mark };
}
