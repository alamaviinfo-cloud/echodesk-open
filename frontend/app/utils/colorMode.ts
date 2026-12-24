export type ColorPreference = "light" | "dark" | "system";
export type ResolvedColorMode = "light" | "dark";
export const COLOR_USER_KEY = "appearance:user";
export const COLOR_KEY_PREFIX = "appearance:mode:";
/** Same light colour as public/manifest.webmanifest, so an installed app does not flicker on launch. */
export const CHROME_COLORS = { light: "#4F46E5", dark: "#1E1B4B" } as const;
/** `?embed=1` forms sit transparently in a charity's own (light) page: they never follow the visitor's dark OS. */
export const EMBED_QUERY = /[?&]embed=1(&|$)/;

export function colorPreference(value: unknown): ColorPreference {
  return value === "light" || value === "dark" ? value : "system";
}

export function resolveColorMode(preference: ColorPreference, systemDark: boolean, embedded = false): ResolvedColorMode {
  if (embedded) return "light";
  return preference === "system" ? systemDark ? "dark" : "light" : preference;
}

export function readColorPreference(storage: Pick<Storage, "getItem">, userId: string | null): ColorPreference {
  try { return colorPreference(storage.getItem(COLOR_KEY_PREFIX + (userId || "guest"))); }
  catch { return "system"; }
}

/** One frame without transitions while the theme flips (`tailwind.css` → `.theme-switching`). */
export function pauseTransitions(doc: Document): void {
  const root = doc.documentElement;
  const frame = doc.defaultView?.requestAnimationFrame?.bind(doc.defaultView);
  if (!frame) return;
  root.classList.add("theme-switching");
  frame(() => frame(() => root.classList.remove("theme-switching")));
}

export function applyColorMode(mode: ResolvedColorMode, doc: Document): void {
  if (doc.documentElement.classList.contains("dark") !== (mode === "dark")) pauseTransitions(doc);
  doc.documentElement.classList.toggle("dark", mode === "dark");
  doc.documentElement.dataset.colorMode = mode;
  // One unqualified meta follows the *selected* theme, not only the OS setting.
  let metas = doc.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]');
  if (!metas.length) {
    const meta = doc.createElement("meta");
    meta.name = "theme-color";
    doc.head.appendChild(meta);
    metas = doc.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]');
  }
  for (const meta of metas) {
    meta.removeAttribute("media");
    meta.content = CHROME_COLORS[mode];
  }
}

/** Shared by the blocking head script and its tests; no network, auth token or user content. */
export function beforePaint() {
  let preference = "system";
  try {
    const user = localStorage.getItem("appearance:user") || "guest";
    preference = localStorage.getItem("appearance:mode:" + user) || "system";
  } catch { /* OS preference still applies when storage is blocked. */ }
  const embedded = /[?&]embed=1(&|$)/.test(location.search);
  const dark = !embedded && (preference === "dark" || (preference !== "light" && typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches));
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.dataset.colorMode = dark ? "dark" : "light";
  let meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
  if (!meta) { meta = document.createElement("meta"); meta.name = "theme-color"; document.head.appendChild(meta); }
  document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach((meta) => {
    meta.removeAttribute("media");
    meta.content = dark ? "#1E1B4B" : "#4F46E5";
  });
}

export const COLOR_MODE_SCRIPT = `(${beforePaint.toString()})();`;
