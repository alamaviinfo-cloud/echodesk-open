import { applyColorMode, COLOR_KEY_PREFIX, COLOR_USER_KEY, EMBED_QUERY, readColorPreference, resolveColorMode, type ColorPreference, type ResolvedColorMode } from "~/utils/colorMode";

/** One controller per browser app, independent from Vue so lifecycle and storage failures are testable. */
export function createColorModeController(win: Window, update: (preference: ColorPreference, mode: ResolvedColorMode) => void) {
  const media = win.matchMedia("(prefers-color-scheme: dark)");
  let userId: string | null = null;
  let preference: ColorPreference = "system";
  const embedded = EMBED_QUERY.test(win.location.search);
  function apply() {
    const mode = resolveColorMode(preference, media.matches, embedded);
    applyColorMode(mode, win.document);
    update(preference, mode);
  }
  function forUser(id: string | null) {
    userId = id;
    try {
      if (id) win.localStorage.setItem(COLOR_USER_KEY, id);
      else win.localStorage.removeItem(COLOR_USER_KEY);
      preference = readColorPreference(win.localStorage, id);
    } catch { preference = "system"; }
    apply();
  }
  function choose(value: ColorPreference) {
    preference = value;
    try { win.localStorage.setItem(COLOR_KEY_PREFIX + (userId || "guest"), value); }
    catch { /* The current page still follows the user's choice. */ }
    apply();
  }
  const systemChanged = () => { if (preference === "system") apply(); };
  const storageChanged = (event: StorageEvent) => {
    if (event.key !== null && event.key !== COLOR_KEY_PREFIX + (userId || "guest")) return;
    try { preference = readColorPreference(win.localStorage, userId); }
    catch { preference = "system"; }
    apply();
  };
  media.addEventListener("change", systemChanged);
  win.addEventListener("storage", storageChanged);
  // Keep the blocking head's choice while the session refresh identifies the signed-in user.
  try { userId = win.localStorage.getItem(COLOR_USER_KEY); }
  catch { /* Private browsing. */ }
  try { preference = readColorPreference(win.localStorage, userId); }
  catch { /* Private browsing. */ }
  apply();
  return { forUser, choose, dispose() { media.removeEventListener("change", systemChanged); win.removeEventListener("storage", storageChanged); } };
}
