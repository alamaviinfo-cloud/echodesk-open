import type { ApiError } from "~/types";
import { CLIENT_HEADERS } from "~/utils/authSync";
import { isClient } from "~/utils/env";
import { reportOrphanSectionLock } from "~/utils/orphanSectionLock";

const SESSION_EXPIRED: ApiError = { detail: "error.auth.invalid_refresh_token", status: 401 };
// Server-side rendering has no session (the access token lives in the browser, the refresh cookie is scoped to
// /api/v1/auth) and no page awaits API data before its HTML is sent, so a call started while rendering on the
// server could only reach the API signed out. It fails at once instead; the browser loads after hydration.
const NOT_IN_SERVER_RENDER: ApiError = { detail: "errors.network", status: 0 };

/**
 * Core API client composable.
 * Handles base URL (same-origin `/api/v1`), auth headers, token refresh, and error normalization.
 */
export function useApi() {
  const config = useRuntimeConfig();
  const auth = useAuth();

  function withAuthHeaders(init?: HeadersInit): { headers: Headers; token: string | null } {
    const headers = new Headers(init);
    for (const [name, value] of Object.entries(CLIENT_HEADERS)) headers.set(name, value);
    const token = auth.accessToken.value;
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return { headers, token };
  }

  /**
   * After a 401 sent with `token`: true when a fresh token is in place for a retry. A refused refresh
   * signs out (back to the login page); a failed one (offline, server restarting) only fails this call.
   */
  async function recoverFrom401(token: string | null): Promise<boolean> {
    if (!token) return false;
    if (await auth.refresh(token)) return true;
    if (!auth.isAuthenticated.value) {
      void auth.logout();
      navigateTo("/auth/login");
      throw { ...SESSION_EXPIRED };
    }
    return false;
  }

  /** fetch with auth header and one token refresh on 401; returns the raw response. */
  async function send(path: string, options: RequestInit & { allowNotModified?: boolean } = {}): Promise<Response> {
    if (!isClient) throw { ...NOT_IN_SERVER_RENDER };
    const url = `${config.public.apiBase}${path}`;
    const { headers, token } = withAuthHeaders(options.headers);

    if (!headers.has("Content-Type") && options.body && typeof options.body === "string") {
      headers.set("Content-Type", "application/json");
    }

    const { allowNotModified: _allowNotModified, ...init } = options;
    const response = await fetch(url, { ...init, headers, credentials: "include" });

    // Token expired — refresh (single flight across tabs) and retry once
    if (response.status === 401 && (await recoverFrom401(token))) {
      headers.set("Authorization", `Bearer ${auth.accessToken.value}`);
      const retryResponse = await fetch(url, { ...init, headers, credentials: "include" });
      if (!retryResponse.ok && !(options.allowNotModified && retryResponse.status === 304)) {
        throw await normalizeError(retryResponse);
      }
      return retryResponse;
    }

    if (!response.ok && !(options.allowNotModified && response.status === 304)) {
      throw await normalizeError(response);
    }
    return response;
  }

  /**
   * A GET that revalidates with `If-None-Match`: `{notModified: true}` when the server answers 304 (the copy
   * the caller kept for `etag` is still current), else the body and its new ETag.
   */
  async function getConditional<T>(path: string, etag: string | null = null): Promise<{ notModified: true; etag: string | null } | { notModified: false; data: T; etag: string | null }> {
    const response = await send(path, { headers: etag ? { "If-None-Match": etag } : undefined, allowNotModified: true });
    const fresh = response.headers.get("ETag");
    if (response.status === 304) return { notModified: true, etag: fresh ?? etag };
    return { notModified: false, data: (await response.json()) as T, etag: fresh };
  }

  /** A private file's bytes for the page itself (previews, Web Share), revalidated by ETag like `getConditional`. */
  async function getBlob(path: string, etag: string | null = null): Promise<{ notModified: true; etag: string | null } | { notModified: false; blob: Blob; etag: string | null; fileName: string | null }> {
    const response = await send(path, { headers: etag ? { "If-None-Match": etag } : undefined, allowNotModified: true });
    const fresh = response.headers.get("ETag");
    if (response.status === 304) return { notModified: true, etag: fresh ?? etag };
    return { notModified: false, blob: await response.blob(), etag: fresh, fileName: dispositionName(response.headers.get("Content-Disposition")) };
  }

  async function request<T>(
    path: string,
    options: RequestInit = {},
  ): Promise<T> {
    const response = await send(path, options);
    // 204 No Content
    if (response.status === 204) {
      return undefined as T;
    }
    return response.json();
  }

  /** File name from Content-Disposition (RFC 5987 `filename*` wins over `filename`). */
  function dispositionName(header: string | null): string | null {
    if (!header) return null;
    const extended = /filename\*=(?:UTF-8'')?([^;]+)/i.exec(header);
    if (extended?.[1]) {
      try {
        return decodeURIComponent(extended[1].trim().replace(/^"|"$/g, ""));
      } catch {
        /* fall through to the plain name */
      }
    }
    const plain = /filename="?([^";]+)"?/i.exec(header);
    return plain?.[1] ?? null;
  }

  /**
   * Download a file produced by the API (xlsx/docx/ics exports) with the same
   * auth + token refresh as JSON calls, then hand it to the browser.
   */
  async function download(path: string, fileName?: string, options: RequestInit = {}): Promise<void> {
    await save(await send(path, options), fileName);
  }

  /**
   * `download` for a list export the server may cut at its row limit: `truncatedAt` = the rows the file kept when it
   * did (`X-Export-Truncated`), else null, so the screen can say the file is not the whole list.
   */
  async function downloadExport(path: string): Promise<{ truncatedAt: number | null }> {
    const response = await send(path);
    await save(response);
    const cut = Number(response.headers.get("X-Export-Truncated"));
    return { truncatedAt: Number.isFinite(cut) && cut > 0 ? cut : null };
  }

  async function save(response: Response, fileName?: string): Promise<void> {
    const blob = await response.blob();
    // A localized name from the caller wins; otherwise use the server's suggestion.
    const name = fileName || dispositionName(response.headers.get("Content-Disposition")) || "download";
    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = name;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  }

  /**
   * Multipart upload that reports progress (0–1). fetch can't observe upload
   * progress, so this uses XHR; a 401 triggers one refresh and a retry.
   */
  function upload<T>(path: string, formData: FormData, onProgress?: (fraction: number) => void): Promise<T> {
    const url = `${config.public.apiBase}${path}`;
    const attempt = (retry: boolean): Promise<T> =>
      new Promise<T>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", url);
        xhr.withCredentials = true;
        const { headers, token } = withAuthHeaders();
        headers.forEach((value, name) => xhr.setRequestHeader(name, value));
        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable) onProgress?.(event.loaded / event.total);
        };
        xhr.onerror = () => reject({ detail: "errors.network", status: 0 } as ApiError);
        xhr.onload = async () => {
          try {
            if (xhr.status === 401 && retry && (await recoverFrom401(token))) {
              attempt(false).then(resolve, reject);
              return;
            }
          } catch (err) {
            reject(err);
            return;
          }
          let body: unknown = null;
          try {
            body = xhr.responseText ? JSON.parse(xhr.responseText) : null;
          } catch {
            body = null;
          }
          if (xhr.status >= 200 && xhr.status < 300) {
            onProgress?.(1);
            resolve(body as T);
          } else {
            const detail = (body as { detail?: string } | null)?.detail;
            reject({ detail: detail || "errors.generic", status: xhr.status } as ApiError);
          }
        };
        xhr.send(formData);
      });
    return attempt(true);
  }

  async function normalizeError(response: Response): Promise<ApiError> {
    try {
      const body = await response.json();
      // Refusals that ask for a confirmation carry counts next to the code (`{detail, added, audience}`,
      // `{detail, recipients}`): they are kept, so the caller can show them and send them back.
      const extra = body && typeof body === "object" && !Array.isArray(body) ? body : {};
      // The orphan section locked (expired, or locked in another tab) shows its lock screen again.
      reportOrphanSectionLock(response.status, body?.detail);
      return {
        ...extra,
        detail: body.detail || "errors.generic",
        status: response.status,
      };
    } catch {
      return {
        detail: "errors.network",
        status: response.status,
      };
    }
  }

  interface ErrorI18n {
    t: (key: string, params?: Record<string, unknown>) => string;
    te: (key: string) => boolean;
  }

  /**
   * i18n accessor that also works outside a component's setup context.
   * resolveError is mostly called from async event handlers, where
   * useI18n() throws — fall back to the global i18n instance there.
   */
  function translator(): ErrorI18n {
    try {
      return useI18n();
    } catch {
      return useNuxtApp().$i18n as ErrorI18n;
    }
  }

  /**
   * Resolve an API error to a localized message.
   * If the detail is an error code (starts with "error."), resolves via i18n.
   * Falls back to the raw detail string or a generic message.
   */
  function resolveError(err: unknown): string {
    const i18n = translator();
    const error = err as ApiError;
    // Some endpoints return a structured detail object (e.g. 409 duplicate); those
    // are handled at the call site — here fall back to a generic message.
    const code = typeof error?.detail === "string" ? error.detail : "errors.generic";

    // Check if it's an error code we have a translation for
    if (code.startsWith("error.")) {
      if (i18n.te(`errors.${code}`)) return i18n.t(`errors.${code}`);
    }

    // Fallback to generic error
    return i18n.t("errors.generic");
  }

  return {
    resolveError,

    /** `signal` cancels a GET that a newer one replaces (e.g. a search on each keystroke). */
    get: <T>(path: string, init?: { signal?: AbortSignal }) => request<T>(path, init?.signal ? { signal: init.signal } : {}),

    getConditional,

    getBlob,

    post: <T>(path: string, body?: unknown) =>
      request<T>(path, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      }),

    /** `headers`: e.g. `If-Match` with the record's `updated_at` (`useConflictSave`). */
    patch: <T>(path: string, body?: unknown, headers?: HeadersInit) =>
      request<T>(path, {
        method: "PATCH",
        body: body ? JSON.stringify(body) : undefined,
        headers,
      }),

    /** `body` for the few DELETEs that name what to remove in JSON (a list of ids, too long for a URL). */
    delete: <T>(path: string, body?: unknown) =>
      request<T>(path, { method: "DELETE", body: body ? JSON.stringify(body) : undefined }),

    put: <T>(path: string, body?: unknown) =>
      request<T>(path, {
        method: "PUT",
        body: body ? JSON.stringify(body) : undefined,
      }),

    /** For file uploads (multipart/form-data) */
    postFile: <T>(path: string, formData: FormData) =>
      request<T>(path, {
        method: "POST",
        body: formData,
      }),

    download,
    downloadExport,
    upload,

    /** For OAuth2 form-encoded login */
    postForm: <T>(path: string, data: Record<string, string>) =>
      request<T>(path, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams(data).toString(),
      }),
  };
}
