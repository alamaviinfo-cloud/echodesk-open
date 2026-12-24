import { describe, it, expect } from "vitest";

import { roleGrantGuard, trimDraft } from "~/utils/roleGrantGuard";
import { ROLES } from "./adminFixtures";

describe("roleGrantGuard (UI only)", () => {
  it("the owner may grant anything at any level", () => {
    const guard = roleGrantGuard({ is_owner: true, permissions: [], roles: [] }, ROLES);
    expect(guard.canGrant("charity.delete")).toBe(true);
    expect(guard.levelAllowed(100)).toBe(true);
  });

  it("a non-owner grants only what they hold, below their highest role level", () => {
    const guard = roleGrantGuard({ is_owner: false, permissions: ["tasks.view"], roles: ["Member", "Manager"] }, ROLES);
    expect(guard.canGrant("tasks.view")).toBe(true);
    expect(guard.canGrant("tasks.manage")).toBe(false);
    expect(guard.maxLevel).toBe(60);
    expect(guard.levelAllowed(59)).toBe(true);
    expect(guard.levelAllowed(60)).toBe(false);
  });

  it("nobody signed in grants nothing", () => {
    expect(roleGrantGuard(null, ROLES).canGrant("tasks.view")).toBe(false);
  });

  it("trimDraft drops what the editor lacks and caps the level; the owner's draft is unchanged", () => {
    const draft = { name: "x", description: "", level: 75, permissions: ["tasks.view", "tasks.manage"] };
    const guard = roleGrantGuard({ is_owner: false, permissions: ["tasks.view"], roles: ["Manager"] }, ROLES);
    expect(trimDraft(draft, guard)).toEqual({ ...draft, level: 59, permissions: ["tasks.view"], trimmed: 1 });
    expect(trimDraft(draft, roleGrantGuard({ is_owner: true, permissions: [], roles: [] }, ROLES))).toEqual({ ...draft, trimmed: 0 });
  });
});
