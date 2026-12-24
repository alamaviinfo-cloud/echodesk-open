import { Bell, CheckSquare, House, Menu, Plus, type LucideIcon } from "lucide-vue-next";
import type { MyTaskCounts } from "~/types";
import { canOpenPath, type PageAccess } from "~/utils/pageRegistry";

export interface MobileTab {
  key: "home" | "notifications" | "quick" | "tasks" | "menu";
  icon: LucideIcon;
  labelKey: string;
  /** Link tabs; `quick` opens the quick-add sheet and `menu` the navigation drawer. */
  to?: string;
}

const TABS: MobileTab[] = [
  { key: "home", icon: House, labelKey: "nav.home", to: "/today" },
  { key: "notifications", icon: Bell, labelKey: "mobile.tabs.notifications", to: "/notifications" },
  { key: "quick", icon: Plus, labelKey: "mobile.tabs.quickAdd" },
  { key: "tasks", icon: CheckSquare, labelKey: "mobile.tabs.tasks", to: "/tasks/me" },
  { key: "menu", icon: Menu, labelKey: "mobile.tabs.menu" },
];

/** The phone tab bar. A tab whose page the person cannot open disappears, and "+" when it has nothing to offer. */
export function mobileTabs(access: PageAccess, hasQuickActions: boolean): MobileTab[] {
  return TABS.filter((tab) => (tab.key === "quick" ? hasQuickActions : !tab.to || canOpenPath(tab.to, access)));
}

/** Tab roots are top-level on phones: the header shows no back arrow there. */
export const MOBILE_TAB_ROOTS = ["/today", "/tasks/me", "/notifications"];

export interface TabBadge {
  count: number;
  /** `danger` = needs attention (overdue, unread); `neutral` = just a count. */
  tone: "danger" | "neutral";
  /** Screen-reader text (i18n key, `{n}`). */
  labelKey: string;
}

/** Tasks: overdue ones in red when there are any, else the open count. */
export function taskTabBadge(counts: MyTaskCounts | null): TabBadge | null {
  if (!counts) return null;
  if (counts.overdue > 0) return { count: counts.overdue, tone: "danger", labelKey: "daily.tabs.overdue" };
  if (counts.open > 0) return { count: counts.open, tone: "neutral", labelKey: "daily.tabs.open" };
  return null;
}

/** Notifications: the unread ones. */
export function notificationTabBadge(unread: number): TabBadge | null {
  return unread > 0 ? { count: unread, tone: "danger", labelKey: "daily.tabs.unread" } : null;
}

/** "99+" keeps the badge inside the icon pill. */
export function badgeText(count: number): string {
  return count > 99 ? "99+" : String(count);
}

// Step-by-step field screens (distribution, signature) need the whole height for their sticky button: the tab bar
// steps aside there.
export function isFocusScreen(path: string): boolean {
  return path.startsWith("/quick/");
}
