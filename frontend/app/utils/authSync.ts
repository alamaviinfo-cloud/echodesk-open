/**
 * Cross-tab plumbing of the sign-in (see `useAuth`): one refresh at a time across every tab of this
 * browser (Web Locks), and a channel on which a tab shares the access token it just got or tells the
 * others the person signed out. Tokens never touch localStorage/sessionStorage.
 */

export const AUTH_CHANNEL_NAME = "echodesk-auth";
export const REFRESH_LOCK_NAME = "echodesk-refresh";

/**
 * Sent on every API call. The backend's cookie routes (refresh, sign-out) require it — a page on another
 * site can't add it without CORS letting it — and with it sign-ins leave the refresh token out of JSON.
 */
export const CLIENT_HEADERS: Readonly<Record<string, string>> = { "X-Requested-With": "echodesk" };

export type AuthMessage =
  | { type: "token"; access_token: string; access_token_expires: string | null }
  | { type: "signout" };

let channel: BroadcastChannel | null = null;

function authChannel(): BroadcastChannel | null {
  if (typeof BroadcastChannel === "undefined") return null;
  channel ??= new BroadcastChannel(AUTH_CHANNEL_NAME);
  return channel;
}

/** To the other tabs only: a channel never hears its own messages. */
export function broadcastAuth(message: AuthMessage): void {
  try {
    authChannel()?.postMessage(message);
  } catch {
    // A closed channel (page unloading) has nobody left to tell.
  }
}

export function onAuthMessage(handler: (message: AuthMessage) => void): () => void {
  const target = authChannel();
  if (!target) return () => {};
  const listener = (event: MessageEvent<AuthMessage>) => handler(event.data);
  target.addEventListener("message", listener);
  return () => target.removeEventListener("message", listener);
}

/** Runs `task` holding the cross-tab refresh lock; where the Web Locks API is missing, just runs it. */
export function withRefreshLock<T>(task: () => Promise<T>): Promise<T> {
  const locks = typeof navigator !== "undefined" ? (navigator as Navigator & { locks?: LockManager }).locks : undefined;
  return locks?.request ? locks.request(REFRESH_LOCK_NAME, task) : task();
}

/** Tests: forget the channel so the next call opens a fresh one. */
export function resetAuthChannel(): void {
  channel?.close();
  channel = null;
}
