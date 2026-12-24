import {
  clearSessionDraft,
  readSessionDraft,
  writeSessionDraft,
} from "~/utils/quickFlowStore";

export interface SessionDraftOptions {
  /** Extra field names to strip from the stored snapshot (in addition to `SENSITIVE_DRAFT_FIELDS`). */
  omit?: readonly string[];
  /** Explicit user id to scope the draft key; defaults to the signed-in user. */
  userId?: () => string | null | undefined;
}

/** Current signed-in user id for scoping session drafts so another user on the same tab never reads them. */
export function sessionDraftUserId(): string {
  try {
    const fromUser = typeof useCurrentUser === "function" ? useCurrentUser()?.user?.value?.id : null;
    if (fromUser) return fromUser;
  } catch {
    // Outside Nuxt context.
  }
  try {
    const fromPerms = typeof useCharity === "function" ? useCharity()?.permissions?.value?.user_id : null;
    if (fromPerms) return fromPerms;
  } catch {
    // Outside Nuxt context.
  }
  return "anon";
}

export function scopedSessionDraftKey(rawKey: string | null, userId?: string | null): string | null {
  if (!rawKey) return null;
  const uid = userId || sessionDraftUserId();
  return `${uid}:${rawKey}`;
}

/**
 * Session-scoped form draft backed by `quickFlowStore` (sessionStorage, 30-min TTL,
 * binary files and sensitive fields stripped, scoped by user id, cleared on save and on sign-out).
 */
export function useSessionDraft<T>(
  key: () => string | null,
  options: SessionDraftOptions = {},
) {
  function resolvedKey(): string | null {
    return scopedSessionDraftKey(key(), options.userId?.());
  }

  function load(): T | null {
    const k = resolvedKey();
    return k ? readSessionDraft<T>(k) : null;
  }

  function save(data: T): void {
    const k = resolvedKey();
    if (k) writeSessionDraft(k, data, { omit: options.omit });
  }

  function clear(): void {
    const k = resolvedKey();
    if (k) clearSessionDraft(k);
  }

  return { load, save, clear, resolvedKey };
}
