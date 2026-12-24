import type { AuthTokens, TwoFactorChallenge } from "~/types/account";
import { broadcastAuth, CLIENT_HEADERS, onAuthMessage, withRefreshLock, type AuthMessage } from "~/utils/authSync";
import { isClient } from "~/utils/env";
import { clearAllSessionDrafts } from "~/utils/quickFlowStore";
import { setSharedDevice } from "~/utils/deviceStorage";
import { wipeSurveyDbs } from "~/utils/surveys/surveyDb";
import { runLocalSignOut } from "~/utils/signOutHooks";

/** Not a token — "this browser has signed in", so a visitor who never did makes no refresh call on load. */
const SESSION_HINT_KEY = "auth_session";
const TICKET_KEY = "auth_two_factor_ticket";
/** Refresh this long before the access token runs out, so requests rarely meet a 401. */
const REFRESH_AHEAD_MS = 60_000;
const MIN_REFRESH_DELAY_MS = 5_000;

/** Why the last sign-in failed: wrong e-mail/password, or too many attempts (429). */
export type LoginError = "invalid" | "rate_limited";
// One per tab: the refresh in flight, the proactive refresh timer and the cross-tab listener.
let inflight: Promise<boolean> | null = null;
let refreshTimer: ReturnType<typeof setTimeout> | null = null;
let stopListening: (() => void) | null = null;

function readSessionHint(): boolean {
  try {
    return localStorage.getItem(SESSION_HINT_KEY) === "1";
  } catch {
    return false;
  }
}

function writeSessionHint(signedIn: boolean): void {
  try {
    if (signedIn) localStorage.setItem(SESSION_HINT_KEY, "1");
    else localStorage.removeItem(SESSION_HINT_KEY);
  } catch {
    // Storage blocked (private browsing): the hint only saves a request.
  }
}

/**
 * Authentication state. The access token (15 minutes) lives only in memory; the refresh token is an
 * HttpOnly cookie the page can't read, sent only to /api/v1/auth. On load and before the access token
 * runs out the app refreshes — one tab at a time (Web Locks), the new token shared with the other tabs
 * (BroadcastChannel), and a sign-out in one tab signs out all of them.
 */
export function useAuth() {
  const accessToken = useState<string | null>("auth:access", () => null);
  const accessExpires = useState<string | null>("auth:accessExpires", () => null);
  const isAuthenticated = computed(() => !!accessToken.value);
  const loginError = useState<LoginError | null>("auth:loginError", () => null);
  const twoFactorTicket = useState<string | null>("auth:twoFactorTicket", () => null);
  const apiBase = useRuntimeConfig().public.apiBase as string;

  function cancelRefreshTimer() {
    if (refreshTimer) clearTimeout(refreshTimer);
    refreshTimer = null;
  }

  function scheduleRefresh(expires: string | null) {
    cancelRefreshTimer();
    const at = expires ? new Date(expires).getTime() : Number.NaN;
    if (!isClient || !Number.isFinite(at)) return;
    const delay = Math.max(at - Date.now() - REFRESH_AHEAD_MS, MIN_REFRESH_DELAY_MS);
    refreshTimer = setTimeout(() => void refresh(accessToken.value), delay);
  }

  /** Use a session access token in this tab (and, unless it came from another tab, in the others). */
  function applyToken(token: string, expires: string | null, share: boolean) {
    accessToken.value = token;
    accessExpires.value = expires;
    scheduleRefresh(expires);
    if (!share) return;
    writeSessionHint(true);
    broadcastAuth({ type: "token", access_token: token, access_token_expires: expires });
  }

  /** Forget the sign-in in this tab only. */
  function clearLocal() {
    cancelRefreshTimer();
    accessToken.value = null;
    accessExpires.value = null;
    setTwoFactorTicket(null);
    if (!isClient) return;
    writeSessionHint(false);
    // Nothing one person wrote or was shown outlives the sign-in (session form drafts, stores in memory).
    clearAllSessionDrafts();
    runLocalSignOut();
    setSharedDevice(null);
    // …nor the surveys' offline copy. Unsent field responses survive an involuntary end of the
    // session (an expired refresh); a deliberate sign-out deletes them too (`useSignOut`).
    void wipeSurveyDbs({ keepUnsent: true });
  }

  function onMessage(message: AuthMessage) {
    if (message.type === "token") {
      applyToken(message.access_token, message.access_token_expires, false);
      return;
    }
    const wasSignedIn = !!accessToken.value;
    clearLocal();
    // A full load drops every per-person cache this tab still holds.
    if (wasSignedIn && isClient) window.location.assign("/auth/login");
  }

  function listen() {
    if (!isClient || stopListening) return;
    stopListening = onAuthMessage(onMessage);
  }

  /** On app start: get an access token from the refresh cookie. */
  async function hydrate(): Promise<void> {
    if (!isClient) return;
    listen();
    if (!readSessionHint()) return;
    await refresh(null);
  }

  /** Sign in with tokens from a sign-in answer (password, 2FA, invitation, new password). */
  function setTokens(tokens: AuthTokens) {
    applyToken(tokens.access_token, tokens.access_token_expires ?? null, true);
  }

  async function requestRefresh(): Promise<boolean> {
    let response: Response;
    try {
      response = await fetch(`${apiBase}/auth/token/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { ...CLIENT_HEADERS },
      });
    } catch {
      return false; // offline: keep what this tab has, the next call tries again
    }
    if (response.status === 401 || response.status === 403) {
      // No valid cookie (expired, signed out, reused): every tab shares it, so every tab is signed out.
      clearLocal();
      broadcastAuth({ type: "signout" });
      return false;
    }
    // A deploy or overload (5xx, 429) is no sign-out: keep the session for the next try.
    if (!response.ok) return false;
    const tokens = (await response.json()) as AuthTokens;
    applyToken(tokens.access_token, tokens.access_token_expires ?? null, true);
    return true;
  }

  /**
   * A new access token. Single flight: callers in this tab share one request, and tabs queue on a lock —
   * a tab that waited finds the token another tab shared meanwhile and makes no request. `stale` is the
   * token the caller saw fail; a different current token means someone already refreshed.
   */
  function refresh(stale: string | null = accessToken.value): Promise<boolean> {
    if (!isClient) return Promise.resolve(false);
    if (accessToken.value && accessToken.value !== stale) return Promise.resolve(true);
    inflight ??= withRefreshLock(async () => {
      if (accessToken.value && accessToken.value !== stale) return true;
      return requestRefresh();
    }).finally(() => {
      inflight = null;
    });
    return inflight;
  }

  async function login(email: string, password: string): Promise<boolean> {
    loginError.value = null;
    // A ticket from an earlier attempt must not send this one to the code page.
    setTwoFactorTicket(null);
    const response = await fetch(`${apiBase}/auth/token`, {
      method: "POST",
      credentials: "include",
      headers: { ...CLIENT_HEADERS, "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ username: email, password }),
    });

    if (!response.ok) {
      loginError.value = response.status === 429 ? "rate_limited" : "invalid";
      return false;
    }

    return acceptSignIn(await response.json());
  }

  /**
   * The answer to a password sign-in: tokens → signed in (true); a 2FA challenge →
   * `twoFactorTicket` is set and the caller sends the person to /auth/two-factor (false).
   */
  function acceptSignIn(result: AuthTokens | TwoFactorChallenge): boolean {
    if ("two_factor_required" in result && result.two_factor_required) {
      setTwoFactorTicket(result.ticket);
      return false;
    }
    setTwoFactorTicket(null);
    setTokens(result as AuthTokens);
    return true;
  }

  function setTwoFactorTicket(ticket: string | null) {
    twoFactorTicket.value = ticket;
    if (!isClient) return;
    // Not a token: a 5-minute ticket that still needs the code. Survives a reload of the code page.
    if (ticket) sessionStorage.setItem(TICKET_KEY, ticket);
    else sessionStorage.removeItem(TICKET_KEY);
  }

  function restoreTwoFactorTicket(): string | null {
    if (!twoFactorTicket.value && isClient) twoFactorTicket.value = sessionStorage.getItem(TICKET_KEY);
    return twoFactorTicket.value;
  }

  /** Second step of a 2FA sign-in: null when signed in, else the error code (or "rate_limited"). */
  async function completeTwoFactor(code: string): Promise<string | null> {
    const ticket = restoreTwoFactorTicket();
    if (!ticket) return "error.auth.two_factor_ticket_invalid";
    const response = await fetch(`${apiBase}/auth/two-factor`, {
      method: "POST",
      credentials: "include",
      headers: { ...CLIENT_HEADERS, "Content-Type": "application/json" },
      body: JSON.stringify({ ticket, code }),
    });
    if (response.status === 429) return "rate_limited";
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = typeof body?.detail === "string" ? body.detail : "errors.generic";
      if (detail === "error.auth.two_factor_ticket_invalid") setTwoFactorTicket(null);
      return detail;
    }
    acceptSignIn(body as AuthTokens);
    return null;
  }

  /** Ends this browser's session on the server: the refresh family is revoked and the cookie cleared. */
  async function endServerSession(): Promise<void> {
    try {
      await fetch(`${apiBase}/auth/logout`, { method: "POST", credentials: "include", headers: { ...CLIENT_HEADERS } });
    } catch {
      // Offline: the cookie stays until it expires, but this tab and the others forget the sign-in now.
    }
  }

  /**
   * Sign out of this browser: every tab forgets the access token and the server drops the refresh
   * cookie. Await it before a full reload, or the reload could refresh the old sign-in back.
   */
  function logout(): Promise<void> {
    clearLocal();
    if (!isClient) return Promise.resolve();
    broadcastAuth({ type: "signout" });
    return endServerSession();
  }

  return {
    accessToken: readonly(accessToken),
    accessExpires: readonly(accessExpires),
    isAuthenticated,
    /** Set when `login` returns false. */
    loginError: readonly(loginError),
    hydrate,
    login,
    refresh,
    logout,
    /** Sign in with tokens issued elsewhere (e.g. account creation from an invitation). */
    setTokens,
    /** Set while a 2FA sign-in waits for its code (`/auth/two-factor`). */
    twoFactorTicket: readonly(twoFactorTicket),
    restoreTwoFactorTicket,
    completeTwoFactor,
    acceptSignIn,
  };
}

/** Tests: drop the tab-wide refresh state. */
export function resetAuthRuntime(): void {
  inflight = null;
  if (refreshTimer) clearTimeout(refreshTimer);
  refreshTimer = null;
  stopListening?.();
  stopListening = null;
}
