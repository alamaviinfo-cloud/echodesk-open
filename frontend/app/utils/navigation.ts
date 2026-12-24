import { PAGE_AREAS, PAGE_REGISTRY, canOpenRule, findPage, type PageAccess, type PageRule, type TitledPage } from "~/utils/pageRegistry";

/**
 * Sub-pages and tabs ⌘K offers next to the registry's titled pages. Each is shown when its `parent` page and its own
 * rule open for the person; the palette lists it under the parent's name. The route guards read `PAGE_REGISTRY` only.
 */
export interface PaletteShortcut extends PageRule {
  key: string;
  to: string;
  /** Registry page the shortcut belongs to (name, icon and rule). */
  parent: string;
  labelKey: string;
  keywordsKey?: string;
}

/** A shortcut to a sub-page takes that page's own rule from the registry, so the two cannot drift apart. */
function shortcut(key: string, to: string, parent: string, labelKey: string, keywordsKey?: string): PaletteShortcut {
  const { permission, anyPermission, module } = findPage(to) ?? {};
  return { key, to, parent, labelKey, keywordsKey, permission, anyPermission, module };
}

export const PALETTE_SHORTCUTS: PaletteShortcut[] = [
  shortcut("orphans-decisions", "/orphans/decisions", "/orphans", "orphans.decisions.title", "nav.keywords.orphansDecisions"),
  shortcut("orphans-waiting", "/orphans/waiting", "/orphans", "orphans.waiting.title", "nav.keywords.orphansWaiting"),
  shortcut("orphans-visits", "/orphans/visits", "/orphans", "orphans.visits.title", "nav.keywords.orphansVisits"),
  shortcut("orphans-visit-collect", "/orphans/visits/collect", "/orphans", "orphans.visits.collect.title", "nav.keywords.orphansVisitCollect"),
  shortcut("orphans-photo-import", "/orphans/photo-import", "/orphans", "nav.photoImport", "nav.keywords.photoImport"),
];

/** ⌘K's pages: every titled registry page this person may open (in the menu or not), with its area's label. */
export function visiblePalettePages(access: PageAccess): { page: TitledPage; areaLabelKey: string }[] {
  return PAGE_REGISTRY.filter((page): page is TitledPage => !!page.labelKey && !!page.icon && canOpenRule(page, access)).map((page) => ({
    page,
    areaLabelKey: PAGE_AREAS[page.area].labelKey,
  }));
}

/** The shortcuts this person may open, each with its parent page (for the name and icon). */
export function visiblePaletteShortcuts(access: PageAccess): { shortcut: PaletteShortcut; item: TitledPage }[] {
  return PALETTE_SHORTCUTS.flatMap((entry) => {
    const parent = findPage(entry.parent) as TitledPage;
    return canOpenRule(parent, access) && canOpenRule(entry, access) ? [{ shortcut: entry, item: parent }] : [];
  });
}
