/**
 * `html.cam`, which is all `assets/css/cam.css`
 * waits for, is on for every page except `?embed=1` (an application form embedded in another site). The blocking head
 * script puts it on before the first paint; `plugins/cam.client.ts` keeps it in step on the client.
 */
export const CAM_CLASS = "cam";
export const REDUCE_TRANSPARENCY_CLASS = "reduce-transparency";
/** + user id (or "guest") → "reduce": the account's "Reduce transparency" on this device. */
export const TRANSPARENCY_KEY_PREFIX = "appearance:transparency:";

export function applyCam(doc: Document, on: boolean): void {
  doc.documentElement.classList.toggle(CAM_CLASS, on);
}

export function applyReduceTransparency(doc: Document, reduce: boolean): void {
  doc.documentElement.classList.toggle(REDUCE_TRANSPARENCY_CLASS, reduce);
}

/** The blocking head script; it is stringified, so it may use only literals. No network, token or user content. */
export function camBeforePaint() {
  try {
    document.documentElement.classList.toggle("cam", !/[?&]embed=1(&|$)/.test(location.search));
    const user = localStorage.getItem("appearance:user") || "guest";
    document.documentElement.classList.toggle("reduce-transparency", localStorage.getItem("appearance:transparency:" + user) === "reduce");
  } catch { /* Storage blocked: the glass design is on (set above); "Reduce transparency" waits for the account card. */ }
}

export const camHeadScript = () => `(${camBeforePaint.toString()})();`;
