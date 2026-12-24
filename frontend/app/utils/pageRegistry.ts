import {
  Baby,
  Bell,
  CheckSquare,
  ClipboardList,
  FolderOpen,
  HandHeart,
  HandHelping,
  History,
  House,
  HouseHeart,
  ListChecks,
  Settings,
  Shield,
  ShieldAlert,
  Users,
  type LucideIcon,
} from "lucide-vue-next";
import type { ModuleKey } from "~/types/modules";

/**
 * The page registry: every staff page of the app with the rule that opens it. The route guards (`permission-guard`,
 * `module-guard`), ⌘K, the breadcrumb and the "can I open it" checks read it; the menu (`utils/menu.ts`) only points
 * at its entries. A page outside the menu keeps its entry here, so it keeps its guard and stays findable in ⌘K.
 */

/** The area a page belongs to: ⌘K's detail line. */
export type PageAreaKey = "home" | "work" | "people" | "admin";

export const PAGE_AREAS: Record<PageAreaKey, { labelKey: string }> = {
  home: { labelKey: "nav.groups.home" },
  work: { labelKey: "nav.groups.work" },
  people: { labelKey: "nav.groups.people" },
  admin: { labelKey: "nav.groups.admin" },
};

/** What the route guards check for a page: its permission(s) and its module. */
export interface PageRule {
  permission?: string;
  /** Opens with any one of these permissions (instead of a single `permission`). */
  anyPermission?: string[];
  /** Module the page belongs to; while it is off the guard says so instead of opening the page. */
  module?: ModuleKey;
}

export interface PageEntry extends PageRule {
  to: string;
  area: PageAreaKey;
  /**
   * A titled page names itself in the breadcrumb, ⌘K and the locked page. Untitled entries only carry a more specific
   * rule for a part of a titled page (`/orphans/import` inside `/orphans`) and borrow its name.
   */
  labelKey?: string;
  icon?: LucideIcon;
  /** i18n key of extra search words for ⌘K (comma separated). */
  keywordsKey?: string;
}

export type TitledPage = PageEntry & { labelKey: string; icon: LucideIcon };

const COLLECT = ["assessments.collect", "assessments.manage"];

export const PAGE_REGISTRY: PageEntry[] = [
  // ── Home ──
  { to: "/today", area: "home", icon: House, labelKey: "nav.home" },
  { to: "/notifications", area: "home", icon: Bell, labelKey: "nav.notifications" },

  // ── Work ──
  { to: "/tasks", area: "work", icon: CheckSquare, labelKey: "nav.tasks", permission: "tasks.view" },
  { to: "/files", area: "work", icon: FolderOpen, labelKey: "nav.files", permission: "files.view", keywordsKey: "nav.keywords.files" },

  // ── People ──
  { to: "/beneficiaries", area: "people", icon: HandHeart, labelKey: "nav.beneficiaries", permission: "beneficiaries.view", module: "beneficiaries" },
  { to: "/beneficiaries/new", area: "people", permission: "beneficiaries.create", module: "beneficiaries" },
  {
    to: "/assessments", area: "people", icon: HouseHeart, labelKey: "nav.assessments", keywordsKey: "nav.keywords.assessments",
    anyPermission: ["assessments.view", ...COLLECT], module: "beneficiaries",
  },
  { to: "/assessments/new", area: "people", anyPermission: COLLECT, module: "beneficiaries" },
  { to: "/assessments/collect", area: "people", anyPermission: COLLECT, module: "beneficiaries" },
  { to: "/volunteers", area: "people", icon: HandHelping, labelKey: "nav.volunteers", permission: "volunteers.view", module: "volunteers" },
  { to: "/volunteers/new", area: "people", permission: "volunteers.create", module: "volunteers" },
  // Application forms bring in volunteers or beneficiaries: whoever may see one of those people works the applications.
  {
    to: "/forms", area: "people", icon: ClipboardList, labelKey: "nav.applicationForms", keywordsKey: "nav.keywords.applicationForms",
    anyPermission: ["volunteers.view", "beneficiaries.view"], module: "applications",
  },
  { to: "/surveys", area: "people", icon: ListChecks, labelKey: "nav.surveys", permission: "surveys.view", module: "surveys" },
  // The list shows only the surveys the person may fill in, so it needs no permission of its own.
  { to: "/surveys/collect", area: "people", module: "surveys" },

  // ── Child files ── (no `orphans.*` permission ends in `.view`; the pages check the finer rules)
  { to: "/orphans", area: "people", icon: Baby, labelKey: "nav.orphans", permission: "orphans.program", module: "orphans" },
  { to: "/orphans/settings", area: "people", permission: "orphans.settings", module: "orphans" },
  { to: "/orphans/import", area: "people", permission: "orphans.import", module: "orphans" },
  { to: "/orphans/fields", area: "people", permission: "orphans.program", module: "orphans" },
  { to: "/orphans/new", area: "people", permission: "orphans.edit", module: "orphans" },
  { to: "/orphans/decisions", area: "people", permission: "orphans.program", module: "orphans" },
  { to: "/orphans/waiting", area: "people", permission: "orphans.program", module: "orphans" },
  { to: "/orphans/visits", area: "people", permission: "orphans.program", module: "orphans" },
  { to: "/orphans/visits/collect", area: "people", anyPermission: ["orphans.edit", "orphans.edit_assigned"], module: "orphans" },
  // The sealed protection records open only for the protection officers, never for the rest of the programme team.
  {
    to: "/orphans/protection", area: "people", icon: ShieldAlert, labelKey: "nav.orphansProtection", keywordsKey: "nav.keywords.orphansProtection",
    permission: "orphans.protection", module: "orphans",
  },
  { to: "/orphans/photo-import", area: "people", anyPermission: ["orphans.import", "assessments.manage", "orphans.settings"], module: "orphans" },

  // ── Admin ──
  { to: "/members", area: "admin", icon: Users, labelKey: "nav.members", permission: "members.view", keywordsKey: "nav.keywords.members" },
  { to: "/roles", area: "admin", icon: Shield, labelKey: "nav.roles", permission: "roles.view", keywordsKey: "nav.keywords.roles" },
  { to: "/history", area: "admin", icon: History, labelKey: "nav.history" },
  { to: "/settings", area: "admin", icon: Settings, labelKey: "nav.settings", permission: "charity.view", keywordsKey: "nav.keywords.settings" },
];

/** `/tasks/1` lies under `/tasks`; `/tasksx` does not. */
export function isNavActive(path: string, to: string): boolean {
  return path === to || path.startsWith(`${to}/`);
}

/** The path part of an address (`/settings?tab=modules` → `/settings`). */
export function pathOf(to: string): string {
  return to.split(/[?#]/)[0] || "/";
}

/** The registry entry with exactly this path. */
export function findPage(to: string): PageEntry | null {
  return PAGE_REGISTRY.find((page) => page.to === to) ?? null;
}

function mostSpecific(path: string, accept: (page: PageEntry) => boolean): PageEntry | null {
  let best: PageEntry | null = null;
  for (const page of PAGE_REGISTRY) {
    if (accept(page) && isNavActive(path, page.to) && (!best || page.to.length > best.to.length)) best = page;
  }
  return best;
}

/**
 * The rule of the most specific page a route falls under (what the route guards check), so `/orphans/protection` is
 * not judged by `/orphans`.
 */
export function findPageRule(path: string): PageEntry | null {
  return mostSpecific(path, () => true);
}

/** The most specific titled page a route falls under: the breadcrumb's page and the locked page's name. */
export function findTitledPage(path: string): TitledPage | null {
  return mostSpecific(path, (page) => !!page.labelKey && !!page.icon) as TitledPage | null;
}

/** What a rule reads about the person and the organization (`usePageAccess().access`). */
export interface PageAccess {
  hasPermission: (codename: string) => boolean;
  hasModule: (key: ModuleKey) => boolean;
}

/** The permission part of a rule: `anyPermission` (any one) or `permission`. */
export function hasPagePermission(rule: PageRule, access: Pick<PageAccess, "hasPermission">): boolean {
  if (rule.anyPermission?.length) return rule.anyPermission.some((code) => access.hasPermission(code));
  return !rule.permission || access.hasPermission(rule.permission);
}

/** Both guards let the page open (no rule: nothing stops it). Every link check uses this, never a copy of the rules. */
export function canOpenRule(rule: PageRule | null, access: PageAccess): boolean {
  if (!rule) return true;
  return (!rule.module || access.hasModule(rule.module)) && hasPagePermission(rule, access);
}

/** Whether an address of the app would open for this person. */
export function canOpenPath(to: string, access: PageAccess): boolean {
  return canOpenRule(findPageRule(pathOf(to)), access);
}
