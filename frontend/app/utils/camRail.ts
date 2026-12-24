import type { LucideIcon } from "lucide-vue-next";
import type { Menu, MenuItem } from "~/utils/menu";

/** A run of entries; a section with a label is an area (its name opens the area's page, its entries fold under it). */
export interface CamRailSection {
  key: string;
  labelKey?: string;
  /** The area's home page, opened by its name (else the name only opens and closes its list). */
  to?: string;
  icon?: LucideIcon;
  /** Drawn in the footer (Settings). */
  pinned?: boolean;
  items: MenuItem[];
}

export interface CamRailEntries {
  sections: CamRailSection[];
  /** Pinned at the bottom. */
  footer: MenuItem[];
}

/**
 * The rail from the menu: Home, every area by name with its entries folding out under it, the way the phone menu
 * shows them, Settings at the bottom. Nothing is added or dropped: the rail is that menu drawn differently.
 */
export function camRailFromMenu(menu: Menu): CamRailEntries {
  const sections: CamRailSection[] = menu.home ? [{ key: "home", items: [menu.home] }] : [];
  for (const area of menu.areas) {
    sections.push({
      key: area.key, labelKey: area.labelKey, icon: area.icon, items: area.items,
      ...(area.home ? { to: area.home.to } : {}),
      ...(area.key === "settings" ? { pinned: true } : {}),
    });
  }
  const settingsArea = menu.areas.some((area) => area.key === "settings");
  return { sections, footer: menu.settings && !settingsArea ? [menu.settings] : [] };
}

/** The area holding the current page (its home page or one of its entries), if any. */
export function camRailAreaOf(entries: CamRailEntries, current: string | null): string | null {
  if (!current) return null;
  const area = entries.sections.find((section) => section.labelKey && (section.to === current || section.items.some((entry) => entry.to === current)));
  return area?.key ?? null;
}

/** An area's name: the current page when it is the area's home page alone, else the area holding it. */
export function camRailAreaState(section: CamRailSection, current: string | null): "page" | "true" | undefined {
  if (!current) return undefined;
  const inItems = section.items.some((entry) => entry.to === current);
  if (section.to === current && !inItems) return "page";
  return inItems ? "true" : undefined;
}
