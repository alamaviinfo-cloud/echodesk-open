import { isClient } from "~/utils/env";

/**
 * Work every sign-out path runs — also the ones that never reach `useSignOut`: a refused refresh (an
 * expired session, `revoke_sessions`), the forced sign-out after a 401, a sign-out in another tab. Memory
 * that holds one person's data registers here, so the next person in this tab never
 * gets it. Nobody signs out in a server render, and nothing unmounts there, so the server keeps no hook.
 */
const hooks = new Set<() => void>();

export function onLocalSignOut(hook: () => void): () => void {
  if (!isClient) return () => {};
  hooks.add(hook);
  return () => hooks.delete(hook);
}

export function runLocalSignOut(): void {
  for (const hook of [...hooks]) {
    try {
      hook();
    } catch {
      // One failing hook never keeps the others from forgetting their data.
    }
  }
}
