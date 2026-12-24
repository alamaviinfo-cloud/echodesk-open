import { isClient } from "~/utils/env";

const STORAGE_KEY = "cam.railPinned";
const ROOT_CLASS = "cam-rail-pinned";

function storedPin(): boolean {
  if (!isClient) return false;
  try {
    return localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

function applyPin(pinned: boolean): void {
  if (!isClient) return;
  document.documentElement.classList.toggle(ROOT_CLASS, pinned);
  try {
    if (pinned) localStorage.setItem(STORAGE_KEY, "1");
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Private mode without storage: the pin lasts for this page only.
  }
}

/**
 * "Keep the menu open": the desktop rail stays open with its labels and the
 * sheet moves aside for it (`html.cam-rail-pinned`). A layout choice of this device, not of
 * the person, so it is kept in this browser and outlives a sign-out.
 */
export function useCamRailPin() {
  const pinned = useState("cam-rail-pinned", storedPin);
  if (isClient) applyPin(pinned.value);
  const toggle = () => {
    pinned.value = !pinned.value;
    applyPin(pinned.value);
  };
  return { pinned: readonly(pinned), toggle };
}
