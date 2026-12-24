import type { RoleGrantGuard } from "~/utils/roleGrantGuard";

/** What the role editor is pre-filled with (a new role; the server stores what it accepts). */
export interface RoleDraft {
  name: string;
  description: string;
  level: number;
  permissions: string[];
}

export interface SuggestedRoleItem {
  key: string;
  module: string;
  name: string;
  description: string;
  hierarchy_level: number;
  permissions: string[];
  role_id: string | null;
  role_permissions: string[];
  matches: boolean;
}

export function isSuggestedRoleItem(value: unknown): value is SuggestedRoleItem {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.key === "string" &&
    typeof v.module === "string" &&
    typeof v.name === "string" &&
    typeof v.hierarchy_level === "number" &&
    Array.isArray(v.permissions)
  );
}

/**
 * Diff between the catalog suggestion (`suggested`) and the org's existing role (`existing`).
 * `removed`: in suggestion but not on existing role; `added`: on existing role but not in suggestion.
 */
export function diffSuggestedPermissions(
  suggested: readonly string[],
  existing: readonly string[],
): { added: string[]; removed: string[] } {
  const sugSet = new Set(suggested);
  const extSet = new Set(existing);
  const removed = [...sugSet].filter((c) => !extSet.has(c)).sort();
  const added = [...extSet].filter((c) => !sugSet.has(c)).sort();
  return { added, removed };
}

/**
 * Mirrors backend grant ceiling (`apps/rbac/suggested_roles.py` / `grants.py`):
 * owners may create any suggestion; non-owners must hold every permission lastingly and stay below their level.
 */
export function canCreateSuggested(item: SuggestedRoleItem, guard: RoleGrantGuard): boolean {
  if (guard.isOwner) return true;
  return guard.levelAllowed(item.hierarchy_level) && item.permissions.every(guard.canGrant);
}

/** Convert a backend suggestion to an editor draft. */
export function suggestedToDraft(item: SuggestedRoleItem): RoleDraft {
  return {
    name: item.name,
    description: item.description,
    level: item.hierarchy_level,
    permissions: [...item.permissions],
  };
}
