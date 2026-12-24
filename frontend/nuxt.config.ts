import { camHeadScript } from "./app/utils/cam";
import { COLOR_MODE_SCRIPT } from "./app/utils/colorMode";
import { PAGE_TRANSITION } from "./app/utils/pageTransition";
import { iconChunk } from "./scripts/icon-chunk.mjs";
import { installTemplateImportsNarrower } from "./scripts/narrow-template-imports.mjs";
// The product name, configured only here.
// Unset, the i18n wording `common.appName` applies (useBrand). Set them at build time too: the static
// head below is rendered before the app runs; public/manifest.webmanifest carries the name as well.
const appName = process.env.NUXT_PUBLIC_APP_NAME || "";
const appShortName = process.env.NUXT_PUBLIC_APP_SHORT_NAME || "";

// Security headers of every page and file the Nuxt server sends. The Content-Security-Policy (with a
// per-response nonce) and the framing rules are set per page by server/plugins/csp.ts. The Referrer-Policy
// keeps paths (invite and form tokens) to ourselves but still sends our origin.
const securityHeaders = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  // Geolocation: the optional location of a visit, an assessment or a survey answer, asked only on that tap.
  "Permissions-Policy": "camera=(self), microphone=(), geolocation=(self), payment=(), usb=(), browsing-topics=()",
};

export default defineNuxtConfig({
  compatibilityDate: "2025-07-15",
  devtools: { enabled: true },

  modules: [
    "@nuxtjs/i18n",
  ],

  // Inter is served from our own origin (OFL-1.1, @fontsource-variable/inter): no third-party font host
  // sees who opens a page. Onest (OFL-1.1, @fontsource-variable/onest) is used only under `html.cam`, and a
  // @font-face file is fetched only when text uses its family, so an embedded form loads none. cam.css loads last.
  css: [
    "@fontsource-variable/inter/wght.css",
    "@fontsource-variable/onest/wght.css",
    "~/assets/css/tailwind.css",
    "~/assets/css/appearance.css",
    "~/assets/css/cam.css",
  ],

  postcss: {
    plugins: {
      tailwindcss: {},
      autoprefixer: {},
    },
  },

  components: [
    { path: "~/components/ui", prefix: "Ui", pathPrefix: false },
    { path: "~/components", pathPrefix: false },
  ],

  runtimeConfig: {
    // Content-Security-Policy of the pages (server/plugins/csp.ts). NUXT_CSP_MODE: "report-only" (default:
    // violations are reported, nothing is blocked), "enforce" or "off"; NUXT_CSP_REPORT_URI: where browsers send reports;
    // NUXT_CSP_MEDIA_ORIGINS: comma-separated origins serving uploaded images and files (MEDIA_BASE_URL, S3).
    csp: {
      mode: "report-only",
      reportUri: "",
      mediaOrigins: "",
    },
    public: {
      // Same origin: the reverse proxy sends /api/* to the backend (dev: nitro.devProxy below), so no CORS,
      // no preflights, and the refresh cookie (Path=/api/v1/auth) is first-party.
      apiBase: "/api/v1",
      appName,
      appShortName,
      // Help pages (NUXT_PUBLIC_HELP_URL, e.g. https://www.example.org/help); "" hides help links.
      helpUrl: "",
    },
  },

  experimental: {
    // A page's code is fetched when a link to it is touched, not when the link is on screen: the menu alone made home
    // download half the product.
    defaults: { nuxtLink: { prefetchOn: { visibility: false, interaction: true } } },
  },

  vite: {
    $client: { build: { rollupOptions: { output: { manualChunks: iconChunk, onlyExplicitManualChunks: true } } } },
  },

  nitro: {
    // Scripts and styles are compressed once at build time at the strongest level.
    compressPublicAssets: { gzip: false, brotli: true },
    // `bun run dev`: /api/** → the backend on :8000 (the browser keeps one origin, as behind the proxy).
    devProxy: {
      "/api": { target: "http://localhost:8000/api" },
    },
  },

  routeRules: {
    "/**": { headers: securityHeaders },
  },

  i18n: {
    // One file per language; a text missing in one falls back to English (i18n/i18n.config.ts).
    locales: [
      { code: "en", language: "en-US", file: "en.json", name: "English", dir: "ltr" },
      { code: "tr", language: "tr-TR", file: "tr.json", name: "Türkçe", dir: "ltr" },
      { code: "ar", language: "ar", file: "ar.json", name: "العربية", dir: "rtl" },
    ],
    // The address carries a hash of the content, so a browser keeps the file for good instead of asking on each visit.
    experimental: { httpCacheDuration: 31_536_000 },
    // Looked up inside `i18n/`; a path that is not found is skipped without a warning.
    vueI18n: "i18n.config.ts",
    // The browser's language, else English; once signed in the account's language, else the organization's, decides
    // (plugins/ui-locale.client.ts) and the cookie only caches it.
    defaultLocale: "en",
    strategy: "no_prefix",
    detectBrowserLanguage: {
      useCookie: true,
      cookieKey: "charity_locale",
      fallbackLocale: "en",
    },
  },

  app: {
    pageTransition: PAGE_TRANSITION,
    head: {
      script: [
        { key: "color-mode-before-paint", innerHTML: COLOR_MODE_SCRIPT, tagPosition: "head", tagPriority: "critical" },
        // The glass look (`html.cam`, off only on `?embed=1`) and the reduced-transparency choice before the first paint.
        { key: "cam-before-paint", innerHTML: camHeadScript(), tagPosition: "head", tagPriority: "critical" },
      ],
      title: appName || "EchoDesk",
      meta: [
        // viewport-fit=cover lets the installed app draw under the notch; the shell pads with env(safe-area-inset-*).
        { name: "viewport", content: "width=device-width, initial-scale=1, viewport-fit=cover" },
        { name: "mobile-web-app-capable", content: "yes" },
        { name: "apple-mobile-web-app-capable", content: "yes" },
        { name: "apple-mobile-web-app-status-bar-style", content: "default" },
        { name: "apple-mobile-web-app-title", content: appShortName || "EchoDesk" },
        { name: "application-name", content: appName || "EchoDesk" },
      ],
      link: [
        { rel: "manifest", href: "/manifest.webmanifest" },
        // `?v=`: raised with the manifest's when the icons are drawn again.
        { rel: "icon", type: "image/png", sizes: "32x32", href: "/icons/favicon-32.png?v=2" },
        { rel: "apple-touch-icon", sizes: "180x180", href: "/icons/apple-touch-icon.png?v=2" },
      ],
    },
  },

  hooks: {
    // Keep runtime template auto-imports working, but narrow `ComponentCustomProperties` in
    // `.nuxt/types/imports.d.ts` to helpers actually used directly in Vue templates (`navigateTo`).
    // Declaring every auto-import as `UnwrapRef<...>` on every `.vue` file costs `vue-tsc` gigabytes of memory.
    "app:templates"(app) {
      installTemplateImportsNarrower(app);
    },
  },
});
