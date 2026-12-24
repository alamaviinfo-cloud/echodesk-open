import { isDesktopDevice, isIosDevice, isMacSafari, isStandaloneDisplay } from "~/utils/pwa";

/** Chrome/Edge/Samsung's install event (not in the DOM typings). */
interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

/** What the install card offers on this device: the browser's own prompt, iOS or Mac Safari instructions, or nothing. */
export type InstallMode = "prompt" | "ios" | "mac-safari" | "none";

export const INSTALL_DISMISS_KEY = "pwa:install-dismissed-at";
export const INSTALL_DISMISS_DAYS = 30;
const DAY_MS = 24 * 60 * 60 * 1000;

// The browser fires `beforeinstallprompt` once, early — often before any page mounts —
// so the plugin captures it into this module state for the card to use later.
let deferredPrompt: BeforeInstallPromptEvent | null = null;
const promptAvailable = ref(false);
const justInstalled = ref(false);

export function captureInstallPrompt(target: Window = window): void {
  target.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    deferredPrompt = event as BeforeInstallPromptEvent;
    promptAvailable.value = true;
  });
  target.addEventListener("appinstalled", () => {
    deferredPrompt = null;
    promptAvailable.value = false;
    justInstalled.value = true;
  });
}

function readDismissedAt(): number {
  try {
    return Number(localStorage.getItem(INSTALL_DISMISS_KEY)) || 0;
  } catch {
    return 0;
  }
}

/**
 * Install-the-app offer. Call `detect()` once mounted (device checks need the browser);
 * until then the mode is "none", so server and client render the same thing.
 */
export function useInstallPrompt() {
  const detected = ref(false);
  const standalone = ref(false);
  const ios = ref(false);
  const macSafari = ref(false);
  const desktop = ref(false);
  const dismissedAt = ref(0);

  function detect() {
    standalone.value = isStandaloneDisplay();
    ios.value = isIosDevice();
    macSafari.value = isMacSafari();
    desktop.value = isDesktopDevice();
    dismissedAt.value = readDismissedAt();
    detected.value = true;
  }

  const isStandalone = computed(() => standalone.value || justInstalled.value);
  const dismissed = computed(() => dismissedAt.value > 0 && Date.now() - dismissedAt.value < INSTALL_DISMISS_DAYS * DAY_MS);

  const mode = computed<InstallMode>(() => {
    if (!detected.value || isStandalone.value) return "none";
    if (promptAvailable.value) return "prompt";
    if (ios.value) return "ios";
    return macSafari.value ? "mac-safari" : "none";
  });

  /** Shows the browser's install dialog; true when the person accepted. */
  async function install(): Promise<boolean> {
    const event = deferredPrompt;
    if (!event) return false;
    await event.prompt();
    const choice = await event.userChoice;
    // A prompt can be shown only once; the browser fires a new event if it may ask again.
    deferredPrompt = null;
    promptAvailable.value = false;
    if (choice.outcome === "accepted") justInstalled.value = true;
    return choice.outcome === "accepted";
  }

  /** "Not now": the card stays away for 30 days on this device. */
  function dismiss() {
    dismissedAt.value = Date.now();
    try {
      localStorage.setItem(INSTALL_DISMISS_KEY, String(dismissedAt.value));
    } catch {
      /* private browsing: dismissed for this visit only */
    }
  }

  return { mode, isStandalone, isIos: readonly(ios), isDesktop: readonly(desktop), dismissed, detect, install, dismiss };
}
