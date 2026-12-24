import { BellRing, Blocks, Building2, History, Shield, UserRound, Users, type LucideIcon } from "lucide-vue-next";
import { canOpenRule, findPageRule, pathOf, type PageAccess } from "~/utils/pageRegistry";

/**
 * The Settings directory: one declarative list of every settings section. The Settings page's list and search and ⌘K's
 * settings rows all read it. A section opens for the person when its page does (the page registry's rule, what the
 * route guards ask) and, for a Settings tab, its own permission allows it. Showing a section is not security: every
 * panel's endpoints check again.
 *
 * To add a section: append it here and add its words under `settings.directory.sections.<id>`.
 */

export type SettingsGroupKey = "personal" | "organization" | "modules" | "team" | "expert";

/** The groups in order; `collapsed` starts closed. A group with no match while searching is not rendered. */
export const SETTINGS_GROUPS: { key: SettingsGroupKey; collapsed?: true }[] = [
  { key: "personal" },
  { key: "organization" },
  { key: "modules" },
  { key: "team" },
  { key: "expert", collapsed: true },
];

export interface SettingsSection {
  id: string;
  group: SettingsGroupKey;
  icon: LucideIcon;
  /** The address the section opens: a page, a page's `?tab=`, or a Settings tab (`/settings?tab=…`). */
  to: string;
  /** The tab's own permission, on top of the target page's rule. */
  permission?: string;
}

const S = "/settings?tab=";

export const SETTINGS_SECTIONS: SettingsSection[] = [
  { id: "account", group: "personal", icon: UserRound, to: "/account" },
  { id: "general", group: "organization", icon: Building2, to: `${S}general` },
  { id: "profile", group: "organization", icon: UserRound, to: `${S}profile` },
  { id: "modules", group: "modules", icon: Blocks, to: `${S}modules` },
  // The reminders and notices the modules send by themselves.
  { id: "autonotify", group: "modules", icon: BellRing, to: `${S}autonotify`, permission: "autonotify.view" },
  // Invitations, role assignment, status and teams: the team page's access tab (the plain /members lists people).
  { id: "members", group: "team", icon: Users, to: "/members?tab=access" },
  { id: "roles", group: "team", icon: Shield, to: "/roles" },
  { id: "history", group: "expert", icon: History, to: "/history" },
];

export const settingsLabelKey = (id: string) => `settings.directory.sections.${id}.label`;
export const settingsDescriptionKey = (id: string) => `settings.directory.sections.${id}.description`;
export const settingsKeywordsKey = (id: string) => `settings.directory.sections.${id}.keywords`;
export const settingsGroupLabelKey = (key: SettingsGroupKey) => `settings.directory.groups.${key}`;

/** Whether the person may open the section: the page guards' rule, then the tab's own permission. */
export function settingsSectionVisible(section: SettingsSection, access: PageAccess): boolean {
  return canOpenRule(findPageRule(pathOf(section.to)), access) && (!section.permission || access.hasPermission(section.permission));
}

/** The sections this person may open, in directory order. */
export function visibleSettingsSections(access: PageAccess): SettingsSection[] {
  return SETTINGS_SECTIONS.filter((section) => settingsSectionVisible(section, access));
}

/** Sections their role does not open: shown with a lock, so people know the setting exists and whom to ask. */
export function lockedSettingsSections(access: PageAccess): SettingsSection[] {
  return SETTINGS_SECTIONS.filter((section) => !settingsSectionVisible(section, access));
}

/** The settings section a `/settings` tab belongs to (for the open section's name). */
export function settingsSectionOfTab(tab: string): SettingsSection | null {
  return SETTINGS_SECTIONS.find((section) => section.to === `${S}${tab}`) ?? null;
}

/** The searchable text of a section (label, description, keywords), already translated. */
export type SettingsText = (section: SettingsSection) => string;

/** Sections whose text holds every word of the query (folded by the caller's `fold`), in directory order. */
export function searchSettingsSections(
  sections: readonly SettingsSection[],
  query: string,
  text: SettingsText,
  fold: (value: string) => string,
): SettingsSection[] {
  const words = fold(query.trim()).split(/\s+/).filter(Boolean);
  if (!words.length) return [...sections];
  return sections.filter((section) => {
    const haystack = fold(text(section));
    return words.every((word) => haystack.includes(word));
  });
}

/**
 * Why a row matched: the first keyword that holds a query word the section's name does
 * not. Empty when the name itself matched.
 */
export function settingsMatchReason(query: string, label: string, keywords: string, fold: (value: string) => string): string {
  const name = fold(label);
  const words = fold(query.trim()).split(/\s+/).filter(Boolean);
  const unnamed = words.filter((word) => !name.includes(word));
  if (!unnamed.length) return "";
  const keywordList = keywords.split(/[\s,]+/).filter(Boolean);
  for (const word of unnamed) {
    const hit = keywordList.find((keyword) => fold(keyword).includes(word));
    if (hit) return hit;
  }
  return "";
}

/** A ⌘K row for a settings section. */
export interface SettingsPaletteRow {
  key: string;
  label: string;
  detail: string;
  to: string;
  icon: LucideIcon;
  words: string;
}

const tabOf = (to: string) => new URLSearchParams(to.split("?")[1] ?? "").get("tab");

/** The settings section an address opens: a Settings tab, or a page the directory links to, its `?tab=` first. */
export function settingsSectionOfAddress(path: string, tab?: string | null): SettingsSection | null {
  if (path === "/settings") return tab ? settingsSectionOfTab(tab) : null;
  const onPath = SETTINGS_SECTIONS.filter((section) => pathOf(section.to) === path);
  return onPath.find((section) => !!tab && tabOf(section.to) === tab) ?? onPath.find((section) => !tabOf(section.to)) ?? null;
}

/** The top bar's trail for a settings address the menu has no entry for: "Settings › Modules". */
export function settingsCrumb(path: string, tab?: string | null): { areaLabelKey: string; labelKey: string; to: string } | null {
  const section = settingsSectionOfAddress(path, tab);
  return section ? { areaLabelKey: "nav.settings", labelKey: settingsLabelKey(section.id), to: section.to } : null;
}
