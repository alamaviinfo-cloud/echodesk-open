/**
 * The pages' Content-Security-Policy (sent by server/plugins/csp.ts). Pure, so vitest checks it.
 *
 * Scripts: our own files plus inline scripts carrying this response's nonce (Nuxt's config/payload
 * scripts) — no 'unsafe-inline', no eval. Styles keep 'unsafe-inline': Vue renders `style="…"`
 * attributes and Vite injects <style> tags, and a style can't run code. No third party is allowed: the only other
 * origins are the API and the one that serves uploaded files, when they are set.
 */

export type CspMode = "report-only" | "enforce" | "off";

/** The backend in development: media and signed file links point at it directly (MEDIA_BASE_URL). */
const DEV_BACKEND = "http://localhost:8000";

/** Pages other websites may frame: the public application forms (`?embed=1`, utils/applicationForms.ts). */
const EMBEDDABLE_PREFIXES = ["/apply/"];

export interface CspOptions {
  nonce: string;
  /** The request path: decides whether the page may be framed. */
  path: string;
  /** `runtimeConfig.public.apiBase`; relative = same origin, absolute = its origin is allowed. */
  apiBase: string;
  /** Comma-separated origins serving uploaded images and files (MEDIA_BASE_URL, an S3 domain). */
  mediaOrigins: string;
  reportUri: string;
  dev: boolean;
}

export function cspHeaderName(mode: string): string | null {
  if (mode === "enforce") return "Content-Security-Policy";
  if (mode === "off") return null;
  return "Content-Security-Policy-Report-Only";
}

export function isEmbeddable(path: string): boolean {
  const pathname = path.split(/[?#]/, 1)[0] ?? "";
  return EMBEDDABLE_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

function originOf(url: string): string {
  try {
    return new URL(url.trim()).origin;
  } catch {
    return ""; // relative (same origin) or empty
  }
}

export function buildContentSecurityPolicy(options: CspOptions): string {
  const api = originOf(options.apiBase);
  const media = options.mediaOrigins.split(",").map(originOf);
  const devBackend = options.dev ? [DEV_BACKEND] : [];
  const directives: Record<string, string[]> = {
    "default-src": ["'self'"],
    "script-src": ["'self'", `'nonce-${options.nonce}'`],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:", api, ...media, ...devBackend],
    "font-src": ["'self'", "data:"],
    // Media origins too: a page reads a private file's bytes for its preview. Dev: Vite's hot-reload socket.
    "connect-src": ["'self'", api, ...media, ...devBackend, ...(options.dev ? ["ws:", "wss:"] : [])],
    "media-src": ["'self'", "blob:", api, ...media, ...devBackend],
    "frame-src": ["'self'"],
    "worker-src": ["'self'"],
    "manifest-src": ["'self'"],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
    "frame-ancestors": [isEmbeddable(options.path) ? "*" : "'none'"],
  };
  if (options.reportUri) directives["report-uri"] = [options.reportUri];
  return Object.entries(directives)
    .map(([name, sources]) => [name, ...new Set(sources.filter(Boolean))].join(" "))
    .join("; ");
}

/** Every <script> tag in a chunk of rendered HTML, with the nonce (tags that already have one are kept). */
export function withNonce(html: string, nonce: string): string {
  return html.replace(/<script\b(?![^>]*\snonce=)/gi, `<script nonce="${nonce}"`);
}

export function randomNonce(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return btoa(String.fromCharCode(...bytes));
}
