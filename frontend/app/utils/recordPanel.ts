import type { LocationQueryRaw } from "vue-router";
/**
 * Rules of the glass record panel, kept free of Vue and the router so they can be tested.
 * `useRecordPanel` keeps the open record in the address; `usePanelRecord` loads it; `UiDrawer`/`UiModal` draw it.
 */

/** The query parameter that holds the open record, as `/volunteers?item=<id>` does. */
export const RECORD_PANEL_PARAM = "item";

export type RecordId = string | number;

/** A record id as the API issues them (uuid, slug, number): anything else in `?item=` is ignored, never put in a path. */
export function isRecordId(value: string): boolean {
  return /^[A-Za-z0-9_-]{1,64}$/.test(value);
}

/** The record before (`-1`) or after (`1`) `current` in the list already on screen; never a record outside it. */
export function neighbourId(ids: readonly RecordId[], current: string, step: -1 | 1): string | null {
  const index = ids.findIndex((id) => String(id) === current);
  if (index < 0) return null;
  const next = ids[index + step];
  return next === undefined ? null : String(next);
}

/** The query with the panel parameter set to `id`, or without it (`""`); other parameters are kept as they are. */
export function queryWithRecord(query: LocationQueryRaw, param: string, id: string): LocationQueryRaw {
  const next: LocationQueryRaw = { ...query };
  if (id) next[param] = id;
  else delete next[param];
  return next;
}

/** Every query parameter a record panel uses (`useRecordPanel` adds its own): the charity link claims and drops them. */
// Listed from the start, since the charity-link middleware runs before a lazily loaded page could register them:
// `task` is the task panel of the board and task pages, so a failed `?charity=` switch drops it on a first visit too.
const panelParams = new Set<string>([RECORD_PANEL_PARAM, "task"]);

export function registerPanelParam(param: string): void {
  panelParams.add(param);
}

export function recordPanelParams(): string[] {
  return [...panelParams];
}

/**
 * A `?charity=<id>&item=<id>` link names the charity its record belongs to. The charity-link middleware holds that
 * claim only while it switches, so a `useRecordPanel` whose address already holds the same id (the redirect is then
 * no navigation at all) opens it in the new charity. Claims are keyed by charity, page, parameter and id; taken once.
 */
const linkClaims = new Set<string>();
const claimKey = (charityId: string, path: string, param: string, record: string) => `${charityId}|${path}|${param}|${record}`;

/** Claims every panel parameter of the link's query for its charity; `null` clears all claims. */
export function claimRecordLink(charityId: string, path: string, query: Record<string, unknown> | null): void {
  linkClaims.clear();
  if (!query) return;
  for (const param of panelParams) {
    const record = query[param];
    if (typeof record === "string" && isRecordId(record)) linkClaims.add(claimKey(charityId, path, param, record));
  }
}

/**
 * True (and the claim is spent) when the last `?charity=` link named exactly this record of this page in this charity.
 * The page is part of the claim: another page holding the same id while the switch runs never reads it (access log).
 */
export function takeRecordLink(charityId: string, path: string, param: string, record: string): boolean {
  return !!charityId && linkClaims.delete(claimKey(charityId, path, param, record));
}

// Widgets that use the arrow keys themselves: the panel must not take ↑/↓ away from them.
const ARROW_OWNER_ROLES = new Set(["listbox", "menu", "menubar", "radiogroup", "slider", "spinbutton", "tablist", "tree", "treegrid", "grid", "combobox", "option", "menuitem", "menuitemradio", "menuitemcheckbox", "tab", "radio"]);

/**
 * ↑/↓ steps to the neighbouring record only when nobody else wants the key: no modifier, not while typing in a field
 * or an editable area, not inside a widget that moves with the arrows, not inside something marked `data-no-step`.
 * A held key does not run through the list: every step is one record read (access log) and one history write.
 */
export function arrowStepFor(event: Pick<KeyboardEvent, "key" | "altKey" | "ctrlKey" | "metaKey" | "shiftKey" | "isComposing" | "repeat" | "target">): -1 | 1 | null {
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return null;
  if (event.repeat) return null;
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.isComposing) return null;
  let el = event.target instanceof Element ? event.target : null;
  while (el) {
    if (el.matches("input, textarea, select, [contenteditable=''], [contenteditable='true'], [data-no-step]")) return null;
    const role = el.getAttribute("role");
    if (role && ARROW_OWNER_ROLES.has(role)) return null;
    if (el.getAttribute("role") === "dialog") break;
    el = el.parentElement;
  }
  return event.key === "ArrowUp" ? -1 : 1;
}

const DEFAULT_PANEL_WIDTH = 480;
const MAX_W = { sm: 384, md: 448, lg: 512, xl: 576, "2xl": 672 } as const;

/** A drawer's desktop width in px, read from its `widthClass` (`sm:w-[560px]`, `sm:w-[34rem]`, `sm:max-w-lg`). */
export function panelWidth(widthClass: string | undefined): number {
  const value = widthClass ?? "";
  const px = /w-\[(\d+)px\]/.exec(value);
  if (px) return Number(px[1]);
  const rem = /w-\[(\d+(?:\.\d+)?)rem\]/.exec(value);
  if (rem) return Math.round(Number(rem[1]) * 16);
  const named = /max-w-(sm|md|lg|xl|2xl)\b/.exec(value);
  return named ? MAX_W[named[1] as keyof typeof MAX_W] : DEFAULT_PANEL_WIDTH;
}

/** Desktop width of a glass `UiModal` by size (`sm` is the bottom confirmation, `full` is not a panel). */
export const CAM_MODAL_WIDTH = { sm: 400, md: 480, lg: 640, xl: 880, full: 0 } as const;
