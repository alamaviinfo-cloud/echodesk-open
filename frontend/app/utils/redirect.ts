/**
 * Where to go after sign-in. Only same-site paths are honoured (no "//host",
 * no auth pages) so a crafted ?redirect= can't bounce users off-site.
 */
export function safeRedirect(value: unknown, fallback = "/today"): string {
  if (typeof value !== "string" || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/auth")) {
    return fallback;
  }
  return value;
}
