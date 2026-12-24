import {
  buildContentSecurityPolicy,
  cspHeaderName,
  isEmbeddable,
  randomNonce,
  withNonce,
} from "../utils/contentSecurityPolicy";

/**
 * Per-page security headers: the Content-Security-Policy with a fresh nonce stamped on every inline
 * script Nuxt renders, and the framing rule (never framed, except the embeddable public forms).
 * NUXT_CSP_MODE=report-only (default) | enforce | off — see nuxt.config.ts `runtimeConfig.csp`.
 */
export default defineNitroPlugin((nitroApp) => {
  nitroApp.hooks.hook("render:html", (html, { event }) => {
    const embeddable = isEmbeddable(event.path);
    // The CSP's frame-ancestors is not enforced while report-only; X-Frame-Options is, in every browser.
    if (!embeddable) setResponseHeader(event, "X-Frame-Options", "DENY");

    const config = useRuntimeConfig(event);
    const header = cspHeaderName(String(config.csp?.mode ?? "report-only"));
    if (!header) return;

    const nonce = randomNonce();
    html.head = html.head.map((chunk) => withNonce(chunk, nonce));
    html.bodyPrepend = html.bodyPrepend.map((chunk) => withNonce(chunk, nonce));
    html.body = html.body.map((chunk) => withNonce(chunk, nonce));
    html.bodyAppend = html.bodyAppend.map((chunk) => withNonce(chunk, nonce));
    setResponseHeader(
      event,
      header,
      buildContentSecurityPolicy({
        nonce,
        path: event.path,
        apiBase: String(config.public.apiBase ?? ""),
        mediaOrigins: String(config.csp?.mediaOrigins ?? ""),
        reportUri: String(config.csp?.reportUri ?? ""),
        dev: import.meta.dev,
      }),
    );
  });
});
