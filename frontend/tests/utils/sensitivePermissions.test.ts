import { describe, it, expect } from "vitest";

import { SENSITIVE_PERMISSIONS, isSensitivePermission } from "~/utils/sensitivePermissions";
import { SEEDED_PERMISSIONS } from "./permissionCatalog";

describe("sensitive permissions against the backend catalogue", () => {
  it("every sensitive codename exists in the backend seed (a renamed one would silently drop out)", () => {
    expect(SENSITIVE_PERMISSIONS.filter((code) => !SEEDED_PERMISSIONS.includes(code))).toEqual([]);
  });

  it("every view_sensitive codename of the seed is in the list", () => {
    expect(SEEDED_PERMISSIONS.filter((code) => code.endsWith(".view_sensitive") && !isSensitivePermission(code))).toEqual([]);
  });
});
