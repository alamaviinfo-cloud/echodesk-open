import { fold } from "~/utils/fold";
import type { Permission, Role } from "~/types";

/** Actions most modules share; they get their own column in the role editor. */
export const COMMON_ACTIONS = ["view", "create", "edit", "delete"] as const;
export type CommonAction = (typeof COMMON_ACTIONS)[number];

export interface PermissionModule {
  /** Codename prefix before the first ".", e.g. "volunteers". */
  key: string;
  common: Partial<Record<CommonAction, Permission>>;
  /** Module-specific actions (export, import, view_sensitive…). */
  others: Permission[];
  codenames: string[];
}

export function moduleOf(codename: string): string {
  const dot = codename.indexOf(".");
  return dot === -1 ? codename : codename.slice(0, dot);
}

export function actionOf(codename: string): string {
  const dot = codename.indexOf(".");
  return dot === -1 ? codename : codename.slice(dot + 1);
}

function isCommon(action: string): action is CommonAction {
  return (COMMON_ACTIONS as readonly string[]).includes(action);
}

/** Groups the permission catalog by module, keeping the catalog's own order. */
export function groupPermissions(permissions: readonly Permission[]): PermissionModule[] {
  const modules = new Map<string, PermissionModule>();
  for (const permission of permissions) {
    const key = moduleOf(permission.codename);
    let group = modules.get(key);
    if (!group) {
      group = { key, common: {}, others: [], codenames: [] };
      modules.set(key, group);
    }
    const action = actionOf(permission.codename);
    if (isCommon(action)) group.common[action] = permission;
    else group.others.push(permission);
    group.codenames.push(permission.codename);
  }
  return [...modules.values()];
}

type Translate = (key: string) => string;
type HasKey = (key: string) => boolean;

/**
 * Translated labels for modules, actions and system roles. Anything without a
 * translation falls back to its codename, so new backend permissions still show.
 */
export function permissionLabels(t: Translate, te: HasKey) {
  const lookup = (key: string, fallback: string) => (te(key) ? t(key) : fallback);
  return {
    module: (key: string) => lookup(`permissions.modules.${key}`, key),
    // vue-i18n keys can't contain "." — "budget.view" is stored as "budget_view".
    action: (action: string) => lookup(`permissions.actions.${action.replace(/\./g, "_")}`, action),
  };
}

/** A permission in plain words for people who don't see codenames ("Files · Delete"). */
export function permissionPlainName(codename: string, t: Translate, te: HasKey): string {
  const labels = permissionLabels(t, te);
  return `${labels.module(moduleOf(codename))} · ${labels.action(actionOf(codename))}`;
}

export interface ModuleSummary {
  key: string;
  label: string;
  /** Every permission of the module is granted. */
  full: boolean;
  actions: string[];
}

/** "Volunteers: view, edit" lines for a role card, in catalog order. */
export function summarizePermissions(
  codenames: readonly string[],
  catalog: readonly PermissionModule[],
  labels: ReturnType<typeof permissionLabels>,
): ModuleSummary[] {
  const granted = new Set(codenames);
  const summary: ModuleSummary[] = [];
  for (const group of catalog) {
    // Common actions first, in column order (view, create, edit, delete), then the rest.
    const rank = (c: string) => {
      const i = (COMMON_ACTIONS as readonly string[]).indexOf(actionOf(c));
      return i === -1 ? COMMON_ACTIONS.length : i;
    };
    const held = group.codenames.filter((c) => granted.has(c)).sort((a, b) => rank(a) - rank(b));
    if (!held.length) continue;
    summary.push({
      key: group.key,
      label: labels.module(group.key),
      full: held.length === group.codenames.length,
      actions: held.map((c) => labels.action(actionOf(c))),
    });
  }
  return summary;
}

const SYSTEM_ROLES = ["Owner", "Admin", "Manager", "Member", "Staff"] as const;
type SystemRoleName = (typeof SYSTEM_ROLES)[number];

/** Descriptions the backend seeds for system roles; edited ones are shown as written. */
const SYSTEM_ROLE_DESCRIPTIONS: Record<SystemRoleName, string> = {
  Owner: "Full access to all organization features",
  Admin: "Administrative access",
  Manager: "Day-to-day operational management",
  Member: "Staff with field work",
  Staff: "Staff (default role)",
};

function isSystemRoleName(name: string): name is SystemRoleName {
  return (SYSTEM_ROLES as readonly string[]).includes(name);
}

function systemRoleLabel(name: SystemRoleName, t: Translate): string {
  return t(`roles.systemNames.${name}`);
}

/**
 * An organization's own role whose name reads like a system role on screen (its own "staff" beside the system "Staff")
 * carries a "custom" mark, so the two never look the same.
 */
function markCustomRoleName(name: string, systemLabels: readonly string[], t: Translate): string {
  const own = fold(name);
  const clash = [...SYSTEM_ROLES, ...systemLabels].some((label) => fold(label) === own);
  return clash ? `${name} (${t("roles.customMark")})` : name;
}

/**
 * System roles are stored in English ("Owner"); show them in the UI language. Pass `isSystem` when the role row is at
 * hand: an organization's own role is then never taken for a system one (its own "Staff"), and an own role named like
 * a system role on screen gets the "custom" mark. A bare name (a list of role names) is read as the system role.
 */
export function roleDisplayName(name: string, t: Translate, isSystem?: boolean): string {
  if (isSystem !== false && isSystemRoleName(name)) return systemRoleLabel(name, t);
  return markCustomRoleName(name, SYSTEM_ROLES.map((code) => systemRoleLabel(code, t)), t);
}

export function roleDisplayDescription(role: Pick<Role, "name" | "description" | "is_system">, t: Translate): string {
  if (role.is_system && isSystemRoleName(role.name) && role.description === SYSTEM_ROLE_DESCRIPTIONS[role.name]) {
    return t(`roles.systemDescriptions.${role.name}`);
  }
  return role.description;
}
