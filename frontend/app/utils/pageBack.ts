import type { InjectionKey } from "vue";
import { findTitledPage } from "~/utils/pageRegistry";
import { MOBILE_TAB_ROOTS } from "~/utils/mobileTabs";

/** Where a page's back link points (set by `PageHeader :back-to`). */
export interface PageBack {
  to: string;
  label?: string;
}

/** `useState` key holding the current page's `PageBack`. */
export const PAGE_BACK_STATE = "page:back";

/**
 * Provided by the app shell: its header shows the back arrow on phones, so
 * `PageHeader` hides its own back link there (one back control per screen).
 */
export const SHELL_BACK_KEY: InjectionKey<boolean> = Symbol("shell-back");

/**
 * The phone header's back target: none on tab roots (they are top level), else
 * the page's own back link, else the section a record page belongs to
 * (`/volunteers/123` → `/volunteers`).
 */
export function mobileBackTarget(path: string, pageBack?: string | null): string | null {
  if (MOBILE_TAB_ROOTS.includes(path)) return null;
  if (pageBack) return pageBack;
  const page = findTitledPage(path);
  return page && path !== page.to ? page.to : null;
}

/**
 * The page the person came from (vue-router keeps it in `history.state.back`), when it is another page. `null` on a direct visit (new tab, shared link) or a tab switch on the
 * same page.
 */
export function previousPage(state: { back?: unknown } | null | undefined, currentPath: string): string | null {
  const back = state?.back;
  if (typeof back !== "string" || !back.startsWith("/")) return null;
  return pathOfLink(back) === currentPath ? null : back;
}

/** The path part of a link (`/settings?tab=profile` → `/settings`). */
export function pathOfLink(to: string): string {
  return to.split(/[?#]/)[0] || "/";
}

/** The registry name of the page a link opens (`/surveys/12` → "nav.surveys"), if it has one. */
export function pageLabelKeyOf(to: string): string | null {
  const page = findTitledPage(pathOfLink(to));
  return page ? page.labelKey : null;
}

/**
 * A page's back link: the page the person came from, named after it, else `fallback` (where the page belongs).
 * Only a named app page counts (not the sign-in or organization picker a first visit comes through).
 * `onlyFrom` keeps the previous page only when its path starts with it (a page opened from Settings gets
 * "← Settings", opened from the menu no back link at all).
 */
export function returnLink(previous: string | null, fallback: PageBack | null, name: (to: string) => string | undefined, onlyFrom?: string): PageBack | null {
  if (!previous || (onlyFrom && !pathOfLink(previous).startsWith(onlyFrom))) return fallback;
  const label = name(previous);
  return label ? { to: previous, label } : fallback;
}
