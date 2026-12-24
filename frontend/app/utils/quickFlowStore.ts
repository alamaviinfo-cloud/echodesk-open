import { onLocalSignOut } from "~/utils/signOutHooks";

/**
 * Keeps quick-flow snapshots and form drafts in sessionStorage, so a phone that
 * reloads the page after a short trip to another app comes back to the same
 * step or text. Files, signatures and sensitive fields are never stored.
 */

/** Older snapshots are dropped: after half an hour the flow starts fresh. */
export const QUICK_FLOW_TTL_MS = 30 * 60 * 1000;

const QUICK_FLOW_PREFIX = "quick-flow:";
const SESSION_DRAFT_PREFIX = "session-draft:";

/** Fields never written to sessionStorage drafts (national ID, health, internal notes). */
export const SENSITIVE_DRAFT_FIELDS = new Set<string>([
  "national_id_number",
  "allergies",
  "medical_conditions",
  "accessibility_needs",
  "dietary_restrictions",
  "notes_internal",
  "disability_type",
  "vulnerability",
]);

export interface QuickFlowSnapshot<S, K extends string> {
  step: K;
  state: S;
  savedAt: number;
  /** The organization the answers were typed in; another one never restores them. */
  owner?: string;
}

export interface SessionDraftSnapshot<T> {
  data: T;
  savedAt: number;
}

function storage(): Storage | null {
  try {
    return typeof sessionStorage === "undefined" ? null : sessionStorage;
  } catch {
    return null; // blocked storage (private browsing, sandboxed webview)
  }
}

function isBinaryFile(value: unknown): boolean {
  if (typeof File !== "undefined" && value instanceof File) return true;
  if (typeof Blob !== "undefined" && value instanceof Blob) return true;
  return false;
}

export function sanitizeDraftValue<T>(value: T, omit?: ReadonlySet<string>): unknown {
  if (value === null || value === undefined) return value;
  if (isBinaryFile(value)) return undefined;
  if (Array.isArray(value)) {
    return value.map((item) => sanitizeDraftValue(item, omit)).filter((item) => item !== undefined);
  }
  if (typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      if (SENSITIVE_DRAFT_FIELDS.has(k) || omit?.has(k)) continue;
      const clean = sanitizeDraftValue(v, omit);
      if (clean !== undefined) out[k] = clean;
    }
    return out;
  }
  return value;
}

export function readQuickFlow<S, K extends string>(key: string, now = Date.now(), owner?: string): QuickFlowSnapshot<S, K> | null {
  try {
    const raw = storage()?.getItem(QUICK_FLOW_PREFIX + key);
    if (!raw) return null;
    const snapshot = JSON.parse(raw) as QuickFlowSnapshot<S, K>;
    const foreign = owner !== undefined && snapshot?.owner !== owner;
    if (!snapshot || foreign || typeof snapshot.savedAt !== "number" || now - snapshot.savedAt > QUICK_FLOW_TTL_MS) {
      clearQuickFlow(key);
      return null;
    }
    return snapshot;
  } catch {
    return null;
  }
}

export function writeQuickFlow<S, K extends string>(key: string, step: K, state: S, now = Date.now(), owner?: string): void {
  try {
    storage()?.setItem(QUICK_FLOW_PREFIX + key, JSON.stringify({ step, state: sanitizeDraftValue(state), savedAt: now, owner }));
  } catch {
    // Quota or blocked storage: the flow still works, it just won't survive a reload.
  }
}

export function clearQuickFlow(key: string): void {
  try {
    storage()?.removeItem(QUICK_FLOW_PREFIX + key);
  } catch {
    // ignore
  }
}

/**
 * "New person" hands the typed search (a name or a phone) to the new-person flow in memory only, never in the address,
 * so it stays out of the history, the server logs and a copied link. Only the organization it was typed in takes it.
 */
let newPersonSearch: { owner: string; text: string } | null = null;

export function handNewPersonSearch(owner: string, text: string): void {
  newPersonSearch = owner && text ? { owner, text } : null;
}

/** Taken once: the typed search, or "" when there is none or it was typed in another organization. */
export function takeNewPersonSearch(owner: string): string {
  const handed = newPersonSearch;
  newPersonSearch = null;
  return handed && handed.owner === owner ? handed.text : "";
}

/** Every quick flow's saved answers (a charity switch: none of them belongs to the new organization). */
export function clearAllQuickFlows(): void {
  newPersonSearch = null;
  const store = storage();
  if (!store) return;
  try {
    const keys: string[] = [];
    for (let i = 0; i < store.length; i++) {
      const k = store.key(i);
      if (k?.startsWith(QUICK_FLOW_PREFIX)) keys.push(k);
    }
    for (const k of keys) store.removeItem(k);
  } catch {
    // ignore
  }
}

export function readSessionDraft<T>(key: string, now = Date.now()): T | null {
  try {
    const raw = storage()?.getItem(SESSION_DRAFT_PREFIX + key);
    if (!raw) return null;
    const snapshot = JSON.parse(raw) as SessionDraftSnapshot<T>;
    if (!snapshot || typeof snapshot.savedAt !== "number" || now - snapshot.savedAt > QUICK_FLOW_TTL_MS) {
      clearSessionDraft(key);
      return null;
    }
    return snapshot.data ?? null;
  } catch {
    return null;
  }
}

export function writeSessionDraft<T>(
  key: string,
  data: T,
  options: { omit?: readonly string[]; now?: number } = {},
): void {
  try {
    const omit = options.omit?.length ? new Set(options.omit) : undefined;
    const clean = sanitizeDraftValue(data, omit);
    storage()?.setItem(SESSION_DRAFT_PREFIX + key, JSON.stringify({ data: clean, savedAt: options.now ?? Date.now() }));
  } catch {
    // Quota or blocked storage: ignore.
  }
}

export function clearSessionDraft(key: string): void {
  try {
    storage()?.removeItem(SESSION_DRAFT_PREFIX + key);
  } catch {
    // ignore
  }
}

export function clearAllSessionDrafts(): void {
  newPersonSearch = null;
  const store = storage();
  if (!store) return;
  try {
    const toRemove: string[] = [];
    for (let i = 0; i < store.length; i++) {
      const k = store.key(i);
      if (k && (k.startsWith(SESSION_DRAFT_PREFIX) || k.startsWith(QUICK_FLOW_PREFIX))) toRemove.push(k);
    }
    for (const k of toRemove) store.removeItem(k);
  } catch {
    // ignore
  }
}

onLocalSignOut(clearAllSessionDrafts);
