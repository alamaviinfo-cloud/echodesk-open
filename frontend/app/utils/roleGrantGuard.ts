import type { Role, UserPermissions } from "~/types";
import type { RoleDraft } from "~/utils/suggestedRoles";

/**
 * What the role editor lets a person switch on or hand out. NOT SECURITY: the server decides
 * (`apps/rbac/grants.py`), and any client can still send what it likes. This only keeps the screen from offering what
 * the server would refuse: a non-owner can switch on only permissions they hold and can pick a level only below their
 * own highest role level. The owner is not limited. Switching off is always allowed.
 */
export interface RoleGrantGuard {
  isOwner: boolean;
  /** The editor's highest role level (the owner: no limit). */
  maxLevel: number;
  canGrant: (codename: string) => boolean;
  levelAllowed: (level: number) => boolean;
}

export const OPEN_GUARD: RoleGrantGuard = { isOwner: true, maxLevel: Infinity, canGrant: () => true, levelAllowed: () => true };

type GuardSubject = Pick<UserPermissions, "is_owner"> & {
  readonly permissions: readonly string[];
  readonly roles: readonly string[];
};

export function roleGrantGuard(me: GuardSubject | null, roles: readonly Role[]): RoleGrantGuard {
  if (me?.is_owner) return OPEN_GUARD;
  const held = new Set(me?.permissions ?? []);
  const names = me?.roles ?? [];
  const myLevel = Math.max(0, ...roles.filter((role) => names.includes(role.name)).map((role) => role.hierarchy_level));
  return {
    isOwner: false,
    maxLevel: myLevel,
    canGrant: (codename) => held.has(codename),
    levelAllowed: (level) => level < myLevel,
  };
}

/** A suggested role cut to what this editor may switch on; `trimmed` = permissions left out. */
export function trimDraft(draft: RoleDraft, guard: RoleGrantGuard): RoleDraft & { trimmed: number } {
  if (guard.isOwner) return { ...draft, trimmed: 0 };
  const permissions = draft.permissions.filter(guard.canGrant);
  return { ...draft, permissions, level: Math.max(0, Math.min(draft.level, guard.maxLevel - 1)), trimmed: draft.permissions.length - permissions.length };
}
