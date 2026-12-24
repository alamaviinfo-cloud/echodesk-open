/**
 * Which status page an error is (`app/error.vue` → `CamStatusPage`): a missing page, no permission or
 * anything else. The words of each live under `ui.cam.status.<kind>`.
 */
export type StatusPageKind = "notFound" | "forbidden" | "error";

export function statusPageKind(statusCode: number | string | undefined): StatusPageKind {
  const code = Number(statusCode);
  if (code === 404) return "notFound";
  if (code === 401 || code === 403) return "forbidden";
  return "error";
}

/** A page the 404 sheet can offer: its address, its name in the UI language and its extra search words. */
export interface StatusPageLink {
  to: string;
  label: string;
  words?: string;
}

export interface StatusPageSuggestion extends StatusPageLink {
  /** `parent`: the address lies under this page (a removed record); `similar`: the address is a near-typo of it. */
  reason: "parent" | "similar";
}

function cleanPath(path: string): string {
  const bare = (path.split(/[?#]/)[0] || "/").toLowerCase().replace(/\/+$/, "");
  return bare || "/";
}

/** Edit distance (insert, delete, change one letter): `/survys` is 1 from `/surveys`. */
function distance(a: string, b: string): number {
  let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(previous[j]! + 1, row[j - 1]! + 1, previous[j - 1]! + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    previous = row;
  }
  return previous[b.length]!;
}

/**
 * "Maybe you were looking for" on the 404 sheet: the page the missing address lies under (a record that was removed or
 * merged lives under its list), then pages whose address is a near-typo of it. Only pages the caller passes, which
 * are the pages the person may open. Closest first, at most `limit`.
 */
export function suggestStatusPages(path: string, pages: StatusPageLink[], limit = 3): StatusPageSuggestion[] {
  const wanted = cleanPath(path);
  if (wanted === "/") return [];
  const parent = pages
    .filter((page) => page.to !== "/" && wanted.startsWith(`${page.to.toLowerCase()}/`))
    .sort((a, b) => b.to.length - a.to.length)[0];
  // A typo is judged on the address up to the first segment that looks like an id, so `/survys/42` finds `/surveys`.
  const head = wanted.split("/").filter((part) => part && !/\d/.test(part)).join("/");
  const near = head
    ? pages
        .filter((page) => page !== parent)
        .map((page) => ({ page, d: distance(`/${head}`, page.to.toLowerCase()) }))
        .filter(({ page, d }) => d > 0 && d <= Math.max(2, Math.floor(page.to.length / 4)))
        .sort((a, b) => a.d - b.d || a.page.to.length - b.page.to.length)
        .map(({ page }) => ({ ...page, reason: "similar" as const }))
    : [];
  return [...(parent ? [{ ...parent, reason: "parent" as const }] : []), ...near].slice(0, limit);
}

/** The 404 sheet's page search: every typed word in the page's name or search words, accents and case folded. */
export function searchStatusPages(query: string, pages: StatusPageLink[], fold: (text: string) => string, limit = 5): StatusPageLink[] {
  const words = fold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return pages.filter((page) => {
    const text = fold(`${page.label} ${page.words ?? ""}`);
    return words.every((word) => text.includes(word));
  }).slice(0, limit);
}
