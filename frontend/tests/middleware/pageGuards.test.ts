import { describe, it, expect, vi } from "vitest";
import { ref } from "vue";

import moduleGuard from "~/middleware/module-guard.global";
import permissionGuard from "~/middleware/permission-guard.global";
import { usePageAccess } from "~/composables/usePageAccess";
import type { ModuleKey } from "~/types/modules";
import { MODULE_KEYS } from "~/utils/modules";
import { PAGE_REGISTRY } from "~/utils/pageRegistry";

// The two route guards, and `canOpen` (every link check), which must answer what the guards answer.

interface State {
  modules: ModuleKey[];
  /** null: not loaded yet. */
  permissions: string[] | null;
  signedIn?: boolean;
  organization?: boolean;
}

const g = globalThis as unknown as Record<string, unknown>;

function stub({ modules, permissions, signedIn = true, organization = true }: State) {
  const held = new Set(permissions ?? []);
  g.navigateTo = vi.fn((to: unknown) => to);
  g.useAuth = () => ({ isAuthenticated: ref(signedIn) });
  g.useCharity = () => ({
    current: ref(organization ? { id: "c-1" } : null),
    permissions: ref(permissions ? { permissions } : null),
    hasPermission: (code: string) => held.has(code),
  });
  g.useModules = () => ({ ensure: async () => {}, hasModule: (key: ModuleKey) => modules.includes(key) });
}

/** Both guards in their order (Nuxt sorts global middleware by name): where they send, or "open". */
async function guards(path: string): Promise<unknown> {
  type Guard = (to: { path: string }) => unknown;
  const moved = await (moduleGuard as unknown as Guard)({ path });
  if (moved !== undefined) return moved;
  return (await (permissionGuard as unknown as Guard)({ path })) ?? "open";
}

const noPermission = (from: string) => ({ path: "/no-access", query: { from } });
const moduleOff = (module: ModuleKey) => ({ path: "/no-access", query: { module } });

describe("page guards", () => {
  it("send a page of a module that is off to the notice that names the module, whatever the role", async () => {
    stub({ modules: ["beneficiaries"], permissions: ["orphans.program", "surveys.view"] });
    expect(await guards("/orphans/o-1")).toEqual(moduleOff("orphans"));
    expect(await guards("/surveys")).toEqual(moduleOff("surveys"));
  });

  it("send a role without the page's permission to the notice, and let the others in", async () => {
    stub({ modules: MODULE_KEYS, permissions: ["beneficiaries.view"] });
    expect(await guards("/beneficiaries/households/h-1")).toBe("open");
    expect(await guards("/beneficiaries/new")).toEqual(noPermission("/beneficiaries/new"));
    expect(await guards("/roles")).toEqual(noPermission("/roles"));
    expect(await guards("/today")).toBe("open");
    expect(await guards("/account")).toBe("open");
  });

  it("open child files with the programme permission; settings, import, new and protection keep their own", async () => {
    stub({ modules: ["orphans"], permissions: ["orphans.program"] });
    expect(await guards("/orphans/o-1")).toBe("open");
    for (const path of ["/orphans/settings", "/orphans/import", "/orphans/new", "/orphans/protection", "/orphans/protection/p-1"]) {
      expect(await guards(path)).toEqual(noPermission(path));
    }
    // A protection officer without the programme permission reaches the sealed records and nothing else of a child.
    stub({ modules: ["orphans"], permissions: ["orphans.protection"] });
    expect(await guards("/orphans/protection")).toBe("open");
    expect(await guards("/orphans/o-1")).toEqual(noPermission("/orphans/o-1"));
  });

  it("open a page with several permissions to any one of them", async () => {
    for (const [permission, outcome] of [["assessments.collect", "open"], ["assessments.manage", "open"], ["assessments.view", noPermission("/assessments/collect")]] as const) {
      stub({ modules: ["beneficiaries"], permissions: [permission] });
      expect(await guards("/assessments/collect")).toEqual(outcome);
    }
  });

  it("stay out of the way before sign-in, without an organization and until the permissions are known", async () => {
    stub({ modules: [], permissions: [], signedIn: false, organization: false });
    expect(await guards("/orphans")).toBe("open");
    stub({ modules: [], permissions: [], organization: false });
    expect(await guards("/orphans")).toBe("open");
    stub({ modules: MODULE_KEYS, permissions: null });
    expect(await guards("/tasks")).toBe("open");
    // Links stay hidden meanwhile.
    expect(usePageAccess().canOpen("/tasks")).toBe(false);
  });

  it("agree with canOpen on every page and sub-page, for every mix of modules and permissions", async () => {
    const every = [...new Set(PAGE_REGISTRY.flatMap((page) => [page.permission, ...(page.anyPermission ?? [])]))].filter((code): code is string => !!code);
    const moduleSets: ModuleKey[][] = [MODULE_KEYS, [], ...MODULE_KEYS.map((key) => [key])];
    const permissionSets = [every, [], every.filter((_, i) => i % 2 === 0), every.filter((_, i) => i % 3 === 1)];
    const mismatches: string[] = [];
    for (const modules of moduleSets) {
      for (const permissions of permissionSets) {
        stub({ modules, permissions });
        const { canOpen } = usePageAccess();
        for (const path of PAGE_REGISTRY.flatMap((page) => [page.to, `${page.to}/x-1`])) {
          const open = (await guards(path)) === "open";
          if (canOpen(`${path}?tab=a`) !== open) mismatches.push(`${path} [${modules}] ${permissions.length} permissions: guards ${open}`);
        }
      }
    }
    expect(mismatches).toEqual([]);
  });
});
