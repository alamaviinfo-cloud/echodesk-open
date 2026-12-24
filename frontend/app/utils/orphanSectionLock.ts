import { ref } from "vue";

/**
 * Any API answer `403 error.orphans.step_up_required` turns this on, so the section's lock screen (`OrphanSectionLock`)
 * shows again even when the lock ended mid-page (15 minutes without a request, or locked in another tab). Client-only
 * state: `useApi` never sends during a server render.
 */
export const ORPHAN_SECTION_LOCKED = "error.orphans.step_up_required";

export const orphanSectionLockedAt = ref(0);

export function reportOrphanSectionLock(status: number, detail: unknown): void {
  if (status === 403 && detail === ORPHAN_SECTION_LOCKED) orphanSectionLockedAt.value = Date.now();
}

/** Pages that open child data. */
export function inOrphanSection(path: string): boolean {
  return path === "/orphans" || path.startsWith("/orphans/");
}
