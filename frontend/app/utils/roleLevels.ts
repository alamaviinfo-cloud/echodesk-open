import type { Role } from "~/types";
import { actionOf, type PermissionModule } from "~/utils/permissions";
import { isSensitivePermission } from "~/utils/sensitivePermissions";

/**
 * The role editor's simple layer: per permission module one of no access / sees / manages, mapped onto the codenames
 * in both directions. A module whose granted codenames fit none of the three is "custom": the editor then points at
 * the detailed matrix, which stays the full truth. Sensitive and organization-level codenames
 * (`SENSITIVE_PERMISSIONS`) are never part of a level; a module made only of them has no row.
 */
export type RoleLevel = "none" | "view" | "manage";
export type ShownLevel = RoleLevel | "custom";

/**
 * Looking codenames: `x.view` and `x.view_…` (e.g. `history.view_all`), never a sensitive one (`utils/sensitivePermissions.ts`: `view_sensitive`, `view_risk`…).
 */
export function isViewCodename(codename: string): boolean {
  if (isSensitivePermission(codename)) return false;
  const action = actionOf(codename);
  return action === "view" || action.startsWith("view_") || action.endsWith(".view");
}

/** The module's codenames the three levels work on: everything but the sensitive ones (granted one by one). */
export function simpleCodenames(module: PermissionModule): string[] {
  return module.codenames.filter((code) => !isSensitivePermission(code));
}

export function viewCodenames(module: PermissionModule): string[] {
  return module.codenames.filter(isViewCodename);
}

/** The levels a module offers: "sees" needs a looking codename, "manages" something beyond looking. None: no row. */
export function levelsOf(module: PermissionModule): RoleLevel[] {
  const simple = simpleCodenames(module);
  if (!simple.length) return [];
  const view = viewCodenames(module);
  return [
    "none",
    ...(view.length ? (["view"] as const) : []),
    ...(view.length < simple.length ? (["manage"] as const) : []),
  ];
}

const sameSet = (a: readonly string[], b: readonly string[]) => a.length === b.length && a.every((code) => b.includes(code));

/**
 * Which of the three the role's ordinary codenames are for this module, or "custom". Sensitive ones do not count
 * (the editor shows them beside the level, `hasSensitiveOn`), so a chosen level always shows as chosen.
 */
export function levelOf(module: PermissionModule, granted: ReadonlySet<string>): ShownLevel {
  const held = simpleCodenames(module).filter((code) => granted.has(code));
  if (!held.length) return "none";
  const view = viewCodenames(module);
  if (view.length && sameSet(held, view)) return "view";
  if (sameSet(held, simpleCodenames(module))) return "manage";
  return "custom";
}

/** A sensitive codename of this module is on. */
export function hasSensitiveOn(module: PermissionModule, granted: ReadonlySet<string>): boolean {
  return module.codenames.some((code) => isSensitivePermission(code) && granted.has(code));
}

function levelCodenames(module: PermissionModule, level: RoleLevel): string[] {
  return level === "none" ? [] : level === "view" ? viewCodenames(module) : simpleCodenames(module);
}

/**
 * The role's codenames with this module set to a level. Sensitive codenames, other modules and unknown codenames
 * are untouched.
 */
export function applyLevel(selected: readonly string[], module: PermissionModule, level: RoleLevel): string[] {
  const own = new Set(simpleCodenames(module));
  return [...selected.filter((code) => !own.has(code)), ...levelCodenames(module, level)];
}

/** What choosing the level takes away from the role (said under the row of a custom module). */
export function removedByLevel(selected: readonly string[], module: PermissionModule, level: RoleLevel): string[] {
  const kept = new Set(levelCodenames(module, level));
  return simpleCodenames(module).filter((code) => selected.includes(code) && !kept.has(code));
}

/** What choosing the level newly switches on (a non-owner may only switch on what they hold, `useRoleGrantGuard`). */
export function addedByLevel(selected: readonly string[], module: PermissionModule, level: RoleLevel): string[] {
  return levelCodenames(module, level).filter((code) => !selected.includes(code));
}

/**
 * The roles a holder of this level may hand out — the server's assignment rule (a role
 * below the assigner's highest level; owners are not bound by it), shown instead of the bare number.
 */
export function assignableRoles(roles: readonly Role[], level: number, exceptId?: string): Role[] {
  return roles.filter((role) => role.id !== exceptId && role.hierarchy_level < level).sort((a, b) => b.hierarchy_level - a.hierarchy_level);
}
