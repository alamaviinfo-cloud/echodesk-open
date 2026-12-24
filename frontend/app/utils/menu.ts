import { Baby, Briefcase, MapPin, Settings, Users, type LucideIcon } from "lucide-vue-next";
import { canOpenRule, findPage, isNavActive, type PageAccess } from "~/utils/pageRegistry";

/**
 * The staff menu: Home, the areas, Settings at the bottom. It only points at `PAGE_REGISTRY` pages, and shows an entry
 * when the page's own rule opens for the person. Menu visibility is not security: the backend decides.
 */

export type MenuAreaKey = "work" | "people" | "orphans" | "settings";

interface MenuItemDef {
  /** The registry page whose rule (and, unless overridden, name and icon) the entry uses. */
  page: string;
  labelKey?: string;
  icon?: LucideIcon;
}

interface MenuAreaDef {
  key: MenuAreaKey;
  labelKey: string;
  icon: LucideIcon;
  /** The page the area's name opens; shown only when the person gets that entry. */
  home: string;
  items: MenuItemDef[];
}

export interface MenuItem {
  to: string;
  labelKey: string;
  icon: LucideIcon;
}

export interface MenuArea {
  key: MenuAreaKey;
  labelKey: string;
  icon: LucideIcon;
  items: MenuItem[];
  home?: MenuItem;
}

export interface Menu {
  home: MenuItem | null;
  areas: MenuArea[];
  settings: MenuItem | null;
}

const HOME = "/today";
const SETTINGS = "/settings";

const AREAS: MenuAreaDef[] = [
  { key: "work", labelKey: "nav.areas.work", icon: Briefcase, home: "/tasks", items: [{ page: "/tasks" }, { page: "/files" }] },
  {
    key: "people",
    labelKey: "nav.areas.people",
    icon: Users,
    home: "/beneficiaries",
    items: [{ page: "/beneficiaries" }, { page: "/assessments" }, { page: "/volunteers" }, { page: "/forms" }, { page: "/surveys" }],
  },
  {
    key: "orphans",
    labelKey: "nav.areas.orphans",
    icon: Baby,
    home: "/orphans",
    items: [
      { page: "/orphans", labelKey: "nav.items.orphanFiles" },
      { page: "/orphans/visits", labelKey: "orphans.visits.title", icon: MapPin },
      // Protection records: only for their officers (the page's own rule).
      { page: "/orphans/protection" },
    ],
  },
  {
    key: "settings",
    labelKey: "nav.settings",
    icon: Settings,
    home: SETTINGS,
    items: [{ page: "/members" }, { page: "/roles" }, { page: "/history" }],
  },
];

function resolve(def: MenuItemDef): MenuItem {
  const page = findPage(def.page);
  const labelKey = def.labelKey ?? page?.labelKey;
  const icon = def.icon ?? page?.icon;
  if (!page || !labelKey || !icon) throw new Error(`Menu entry ${def.page} has no named page in PAGE_REGISTRY`);
  return { to: page.to, labelKey, icon };
}

const opens = (path: string, access: PageAccess) => canOpenRule(findPage(path), access);

/** The menu for this person; areas without an entry disappear. */
export function visibleMenu(access: PageAccess): Menu {
  const home = opens(HOME, access) ? resolve({ page: HOME }) : null;
  const settings = opens(SETTINGS, access) ? resolve({ page: SETTINGS }) : null;
  const areas = AREAS.map((area): MenuArea => {
    const items = area.items.filter((def) => opens(def.page, access)).map(resolve);
    const areaHome = [...items, settings].find((item) => item?.to === area.home);
    return { key: area.key, labelKey: area.labelKey, icon: area.icon, items, ...(areaHome ? { home: areaHome } : {}) };
  }).filter((area) => area.items.length > 0);
  return { home, areas, settings };
}

/** Every link in the menu: Home, the areas' entries, Settings. */
export function menuItems(menu: Menu): MenuItem[] {
  return [...(menu.home ? [menu.home] : []), ...menu.areas.flatMap((area) => area.items), ...(menu.settings ? [menu.settings] : [])];
}

/** The menu entry a route belongs to: the most specific path. */
export function activeMenuItem(menu: Menu, path: string): { area: MenuArea | null; item: MenuItem } | null {
  const all: { area: MenuArea | null; item: MenuItem }[] = [
    ...(menu.home ? [{ area: null, item: menu.home }] : []),
    ...menu.areas.flatMap((area) => area.items.map((item) => ({ area, item }))),
    ...(menu.settings ? [{ area: null, item: menu.settings }] : []),
  ];
  const matching = all.filter(({ item }) => isNavActive(path, item.to));
  return matching.sort((a, b) => b.item.to.length - a.item.to.length)[0] ?? null;
}

const EVERYTHING: PageAccess = { hasPermission: () => true, hasModule: () => true };

/** The breadcrumb's area and entry for a route, as the menu names them. `null` for Home, Settings and other pages. */
export function menuCrumb(path: string): { areaLabelKey: string; labelKey: string; to: string } | null {
  const hit = activeMenuItem(visibleMenu(EVERYTHING), path);
  if (!hit?.area) return null;
  return { areaLabelKey: hit.area.labelKey, labelKey: hit.item.labelKey, to: hit.item.to };
}

/** The entries an area adds to the menu once this module is on (settings → Modules). */
export function menuAddedByModule(module: string, hasModule: PageAccess["hasModule"]): MenuItem[] {
  const withKey = (on: boolean): PageAccess => ({ hasPermission: () => true, hasModule: (key) => (key === module ? on : hasModule(key)) });
  const before = new Set(menuItems(visibleMenu(withKey(false))).map((item) => item.to));
  return menuItems(visibleMenu(withKey(true))).filter((item) => !before.has(item.to));
}

/** The menu someone holding exactly these permissions gets: the role editor's preview. */
export function menuForPermissions(permissions: readonly string[], hasModule: PageAccess["hasModule"]): Menu {
  const held = new Set(permissions);
  return visibleMenu({ hasPermission: (code) => held.has(code), hasModule });
}
