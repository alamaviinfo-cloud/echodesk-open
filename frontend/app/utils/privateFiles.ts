import type { InjectionKey } from "vue";
import { onLocalSignOut } from "~/utils/signOutHooks";

/**
 * Private file links (backend `apps.uploads.links`): files, attachments and signatures are served from
 * `/api/v1/private-files/{token}`. A link names one viewer and ends with the 15-minute window after the one it was
 * minted in, so it lives at least 15 minutes; after that the server answers 404. The page cannot tell from the URL when
 * it was minted, so it notes when it first saw each link and asks for a fresh one before opening a link older than
 * `LINK_FRESH_MS`.
 */
export const LINK_FRESH_MS = 12 * 60 * 1000;

/** A link that expires (the per-viewer private-file route); anything else opens as it is. */
export function isExpiringLink(url: string): boolean {
  return url.includes("/private-files/");
}

// When each link was first seen in this tab. Memory only (a link names its viewer): never stored, never logged,
// forgotten on sign-out. Capped so a long session does not grow it without bound.
const SEEN_MAX = 500;
const seen = new Map<string, number>();
onLocalSignOut(() => seen.clear());

export function noteLinkSeen(url: string, now = Date.now()): number {
  const known = seen.get(url);
  if (known !== undefined) return known;
  if (seen.size >= SEEN_MAX) seen.delete(seen.keys().next().value as string);
  seen.set(url, now);
  return now;
}

/** Whether a link can still be opened as it is (not an expiring link, or seen recently enough). */
export function isLinkFresh(url: string, now = Date.now()): boolean {
  if (!url || !isExpiringLink(url)) return true;
  return now - noteLinkSeen(url, now) < LINK_FRESH_MS;
}

/** A list that owns its rows provides this so each row can ask for its own fresh link (by record id). */
export type FreshLinkLoader = (id: string) => Promise<string | null>;
export const FRESH_FILE_LINK: InjectionKey<FreshLinkLoader> = Symbol("freshFileLink");
