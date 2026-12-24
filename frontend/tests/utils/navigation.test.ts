import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, it, expect } from "vitest";
import en from "../../i18n/locales/en.json";
import { SEEDED_PERMISSIONS } from "./permissionCatalog";
import type { ModuleKey } from "~/types/modules";
import { activeMenuItem, menuAddedByModule, menuForPermissions, menuItems, visibleMenu } from "~/utils/menu";
import { PALETTE_SHORTCUTS, visiblePalettePages, visiblePaletteShortcuts } from "~/utils/navigation";
import { PAGE_REGISTRY, canOpenPath, findPageRule, findTitledPage, isNavActive, type PageAccess } from "~/utils/pageRegistry";

const access = (permissions: string[] | "all", modules: ModuleKey[] | "all" = "all"): PageAccess => ({
  hasPermission: (code) => permissions === "all" || permissions.includes(code),
  hasModule: (key) => modules === "all" || modules.includes(key),
});
const routes = (who: PageAccess) => menuItems(visibleMenu(who)).map((item) => item.to);

const text = (key: string) => key.split(".").reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], en);
const pageExists = (path: string) => ["", "/index"].some((end) => existsSync(resolve(__dirname, `../../app/pages${path}${end}.vue`)));

describe("page registry", () => {
  it("names only pages that exist, once each, with words and permissions that exist", () => {
    const paths = PAGE_REGISTRY.map((page) => page.to);
    expect(new Set(paths).size).toBe(paths.length);
    expect(paths.filter((path) => !pageExists(path))).toEqual([]);
    expect(PAGE_REGISTRY.flatMap((page) => [page.labelKey, page.keywordsKey]).filter((key) => key && typeof text(key) !== "string")).toEqual([]);
    const named = PAGE_REGISTRY.flatMap((page) => [page.permission, ...(page.anyPermission ?? [])]).filter((code): code is string => !!code);
    expect(named.filter((code) => !SEEDED_PERMISSIONS.includes(code))).toEqual([]);
  });

  it("judges a route by its most specific page and never by a name that only starts the same", () => {
    expect(findPageRule("/orphans/protection/p-1")?.permission).toBe("orphans.protection");
    expect(findPageRule("/orphans/o-1")?.permission).toBe("orphans.program");
    expect(isNavActive("/tasksx", "/tasks")).toBe(false);
    expect(findTitledPage("/orphans/import")?.to).toBe("/orphans");
    expect(findPageRule("/auth/login")).toBeNull();
    expect(canOpenPath("/settings?tab=modules", access([]))).toBe(false);
  });
});

describe("menu", () => {
  it("shows what the role may open and drops the areas that end up empty", () => {
    expect(routes(access([]))).toEqual(["/today", "/history"]);
    const menu = menuForPermissions(["tasks.view", "beneficiaries.view"], () => true);
    expect(menuItems(menu).map((item) => item.to)).toEqual(["/today", "/tasks", "/beneficiaries", "/forms", "/history"]);
    expect(menu.areas.every((area) => area.items.length > 0)).toBe(true);
  });

  it("hides the pages of a module that is off and says what switching it on adds", () => {
    const off = routes(access("all", ["beneficiaries"]));
    expect(off).toContain("/assessments");
    for (const path of ["/orphans", "/surveys", "/forms", "/volunteers"]) expect(off).not.toContain(path);
    expect(menuAddedByModule("orphans", (key) => key === "beneficiaries").map((item) => item.to)).toEqual(["/orphans", "/orphans/visits", "/orphans/protection"]);
  });

  it("offers the protection records only to their officers", () => {
    expect(routes(access(["orphans.program"]))).not.toContain("/orphans/protection");
    expect(routes(access(["orphans.protection"]))).toContain("/orphans/protection");
  });

  it("marks the most specific entry as the current one", () => {
    const menu = visibleMenu(access("all"));
    expect(activeMenuItem(menu, "/orphans/visits/collect")?.item.to).toBe("/orphans/visits");
    expect(activeMenuItem(menu, "/orphans/o-1")?.item.to).toBe("/orphans");
    expect(activeMenuItem(menu, "/account")).toBeNull();
  });
});

describe("command palette", () => {
  it("lists only pages and shortcuts the person may open", () => {
    expect(visiblePalettePages(access(["tasks.view"])).map(({ page }) => page.to)).toEqual(["/today", "/notifications", "/tasks", "/history"]);
    expect(visiblePaletteShortcuts(access([]))).toEqual([]);
    // Someone who may import but not open the files gets no shortcut under them.
    expect(visiblePaletteShortcuts(access(["orphans.import"]))).toEqual([]);
    expect(visiblePaletteShortcuts(access("all"))).toHaveLength(PALETTE_SHORTCUTS.length);
    expect(PALETTE_SHORTCUTS.filter(({ to, labelKey }) => !pageExists(to) || typeof text(labelKey) !== "string")).toEqual([]);
  });
});
