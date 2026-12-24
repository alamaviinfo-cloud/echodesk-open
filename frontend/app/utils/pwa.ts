/**
 * Installed-app (PWA) helpers: device detection, and the service worker.
 * Browser-only: every caller runs on the client (plugins, onMounted, click handlers).
 */

export const SERVICE_WORKER_URL = "/sw.js";
/** Dev builds register the service worker only after `?sw=1` (kept here until `?sw=0`). */
export const DEV_SW_FLAG = "pwa:dev-sw";

interface NavigatorLike {
  userAgent: string;
  platform?: string;
  maxTouchPoints?: number;
  standalone?: boolean;
}

/** iPhone / iPad (iPadOS reports itself as a Mac with a touch screen). */
export function isIosDevice(nav: NavigatorLike = navigator): boolean {
  return /iPad|iPhone|iPod/.test(nav.userAgent) || (nav.platform === "MacIntel" && (nav.maxTouchPoints ?? 0) > 1);
}

/** A computer rather than a phone or tablet: the install card then speaks of the computer, not of the home screen. */
export function isDesktopDevice(nav: NavigatorLike = navigator): boolean {
  return !isIosDevice(nav) && !/Android|Mobile/i.test(nav.userAgent);
}

/**
 * Safari on a Mac that has "Add to Dock" (Safari 17, macOS Sonoma): it never fires an install prompt, so the card
 * explains the menu. The user agent must end at Safari's own token: Chrome, Edge and other WebKit browsers don't match.
 */
export function isMacSafari(nav: NavigatorLike = navigator): boolean {
  if (isIosDevice(nav) || !/Macintosh/.test(nav.userAgent)) return false;
  const version = /Version\/(\d+)[\d.]* Safari\/[\d.]+$/.exec(nav.userAgent);
  return !!version && Number(version[1]) >= 17;
}

/** Opened from the home screen / as an installed app rather than in a browser tab. */
export function isStandaloneDisplay(win: Window = window): boolean {
  const iosStandalone = (win.navigator as NavigatorLike).standalone === true;
  return iosStandalone || (typeof win.matchMedia === "function" && win.matchMedia("(display-mode: standalone)").matches);
}

/**
 * Production always registers the service worker; dev only when asked (`?sw=1`, remembered),
 * so HMR and debugging stay as they are by default. `?sw=0` turns it off again.
 */
export function serviceWorkerWanted(isDevBuild: boolean, search: string, storage: Storage = localStorage): boolean {
  if (!isDevBuild) return true;
  const flag = new URLSearchParams(search).get("sw");
  try {
    if (flag === "1") storage.setItem(DEV_SW_FLAG, "1");
    if (flag === "0") storage.removeItem(DEV_SW_FLAG);
    return storage.getItem(DEV_SW_FLAG) === "1";
  } catch {
    return flag === "1";
  }
}

export async function registerServiceWorker(): Promise<ServiceWorkerRegistration> {
  return navigator.serviceWorker.register(SERVICE_WORKER_URL, { scope: "/", updateViaCache: "none" });
}

export async function unregisterServiceWorkers(): Promise<void> {
  const registrations = await navigator.serviceWorker.getRegistrations();
  await Promise.all(registrations.map((registration) => registration.unregister()));
}
