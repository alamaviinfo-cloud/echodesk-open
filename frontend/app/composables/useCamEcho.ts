import { camEcho, camLand } from "~/utils/camMotion";
import { isClient } from "~/utils/env";

/** How long a new record may take to show up (the list reloads, or its own page opens) before the echo is dropped. */
const WAIT_MS = 6000;
/** A row that just arrived lands first; the echo follows once it has settled (and a page change has finished). */
const SETTLE_MS = 240;

let stopWaiting: (() => void) | null = null;

function findEchoTarget(id: string): HTMLElement | null {
  for (const el of Array.from(document.querySelectorAll<HTMLElement>("[data-echo-id]"))) {
    if (el.dataset.echoId !== id) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width > 2 && rect.height > 2) return el;
  }
  return null;
}

/**
 * The success echo for a record that was just saved (catalog 12, the product's signature). Whatever
 * shows the record marks itself with `data-echo-id` (every `UiDataList` row and card, `DetailShell`'s header). A record
 * already on screen echoes at once; a new one is waited for, so it works whether the list reloads or the record's own
 * page opens: it lands (`camLand`) and then echoes (`camEcho`). One record at a time; nothing happens if it never shows.
 */
export function camAnnounce(id: string | number | null | undefined, tone: "done" | "brand" = "done") {
  if (!isClient || id === null || id === undefined || id === "") return;
  const key = String(id);
  stopWaiting?.();
  const present = findEchoTarget(key);
  if (present) {
    camEcho(present, tone);
    return;
  }
  if (typeof MutationObserver !== "function") return;
  const observer = new MutationObserver(() => {
    const el = findEchoTarget(key);
    if (!el) return;
    stop();
    camLand(el);
    setTimeout(() => {
      if (el.isConnected) camEcho(el, tone);
    }, SETTLE_MS);
  });
  const timer = setTimeout(() => stop(), WAIT_MS);
  function stop() {
    observer.disconnect();
    clearTimeout(timer);
    if (stopWaiting === stop) stopWaiting = null;
  }
  stopWaiting = stop;
  observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-echo-id"] });
}

export function useCamEcho() {
  return { announce: camAnnounce };
}
