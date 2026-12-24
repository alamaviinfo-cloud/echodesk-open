import { Baby, ClipboardList, HandHeart, HandHelping, ListChecks, Package, type LucideIcon } from "lucide-vue-next";
import type { ModuleKey } from "~/types/modules";

/** The modules an organization can switch on or off, in the backend's catalog order (`apps/modules/catalog.py`). */
export const MODULES: { key: ModuleKey; icon: LucideIcon }[] = [
  { key: "beneficiaries", icon: HandHeart },
  { key: "orphans", icon: Baby },
  { key: "surveys", icon: ListChecks },
  { key: "applications", icon: ClipboardList },
  { key: "volunteers", icon: HandHelping },
];

export const MODULE_KEYS: ModuleKey[] = MODULES.map((m) => m.key);

// A module whose page sits in the menu under its own name is called by that name everywhere (settings → Modules,
// toasts), so the two can never drift apart.
const MENU_NAMED: Partial<Record<string, string>> = { beneficiaries: "nav.beneficiaries" };

/** i18n key of a module's display name. */
export function moduleLabelKey(key: string): string {
  return MENU_NAMED[key] ?? `modules.${key}`;
}

/** i18n key of a module's one-line description (settings → Modules). */
export function moduleDescriptionKey(key: string): string {
  return `modules.descriptions.${key}`;
}

export function moduleIcon(key: string): LucideIcon {
  return MODULES.find((m) => m.key === key)?.icon ?? Package;
}
