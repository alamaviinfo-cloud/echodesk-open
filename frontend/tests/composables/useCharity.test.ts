import { describe, it, expect, beforeEach, vi } from "vitest";

import { useCharity } from "~/composables/useCharity";

// useState is stubbed to a fresh ref per call; share one store so both handles see it.
const store: Record<string, ReturnType<typeof ref>> = {};
beforeEach(() => {
  for (const key of Object.keys(store)) delete store[key];
  (globalThis as any).useState = (key: string, init?: () => unknown) => (store[key] ??= ref(init ? init() : null));
  localStorage.clear();
});

const charityA = { id: "a", name: "A" } as never;
const charityB = { id: "b", name: "B" } as never;
const perms = { permissions: ["tasks.view"], roles: ["Member"], membership_id: "m" } as never;

describe("useCharity", () => {
  it("stores permissions through setPermissions (the exposed ref is read-only)", () => {
    const charity = useCharity();
    charity.setCurrent(charityA);
    charity.setPermissions(perms);
    expect(charity.hasPermission("tasks.view")).toBe(true);
    expect(localStorage.getItem("current_charity_id")).toBe("a");
  });

  it("drops the previous charity's permissions when switching charity", () => {
    const charity = useCharity();
    charity.setCurrent(charityA);
    charity.setPermissions(perms);
    charity.setCurrent(charityA); // same charity (e.g. after editing it): keep them
    expect(charity.hasPermission("tasks.view")).toBe(true);
    charity.setCurrent(charityB);
    expect(charity.hasPermission("tasks.view")).toBe(false);
  });

  it("reads ownership from is_owner, not from a role called Owner", () => {
    const charity = useCharity();
    charity.setCurrent(charityA);
    charity.setPermissions({ permissions: [], roles: ["Owner"], membership_id: "m" } as never);
    expect(charity.isOwner.value).toBe(false);
    charity.setPermissions({ permissions: [], roles: ["Founder"], membership_id: "m", is_owner: true } as never);
    expect(charity.isOwner.value).toBe(true);
  });
});

describe("useCharity — startup (one bootstrap request)", () => {
  const boot = {
    charity: { id: "a", name: "A" },
    permissions: { permissions: ["tasks.view", "files.view"], roles: ["Member"], membership_id: "m" },
    modules: ["beneficiaries"],
    unread_notifications: 7,
  };

  function stubBootstrap(answer: unknown) {
    const api = { get: vi.fn(() => (answer instanceof Error ? Promise.reject(answer) : Promise.resolve(answer))) };
    const modules = { seed: vi.fn() };
    const g = globalThis as any;
    g.useApi = () => api;
    g.useModules = () => modules;
    return { api, modules };
  }

  it("restores the stored charity with permissions, modules and unread count from one request", async () => {
    const { api, modules } = stubBootstrap(boot);
    localStorage.setItem("current_charity_id", "a");
    const charity = useCharity();
    await charity.hydrate();
    expect(api.get).toHaveBeenCalledTimes(1);
    expect(api.get).toHaveBeenCalledWith("/charities/a/bootstrap");
    expect(charity.current.value).toEqual(boot.charity);
    expect(charity.hasPermission("files.view")).toBe(true);
    expect(modules.seed).toHaveBeenCalledWith("a", boot);
    expect(store["notifications:unread"]!.value).toBe(7);
    expect(charity.isBootstrapped("a")).toBe(true);
  });

  it("forgets a charity it can no longer open", async () => {
    stubBootstrap(new Error("403"));
    localStorage.setItem("current_charity_id", "a");
    const charity = useCharity();
    await charity.hydrate();
    expect(charity.current.value).toBeNull();
    expect(localStorage.getItem("current_charity_id")).toBeNull();
  });

  it("asks nothing without a stored charity", async () => {
    const { api } = stubBootstrap(boot);
    await useCharity().hydrate();
    expect(api.get).not.toHaveBeenCalled();
  });

  it("a switch or sign-out drops the bootstrap marker", async () => {
    stubBootstrap(boot);
    const charity = useCharity();
    await charity.load("a");
    expect(charity.isBootstrapped("a")).toBe(true);
    charity.setCurrent(charityB);
    expect(charity.isBootstrapped("a")).toBe(false);
    await charity.load("a");
    charity.clear();
    expect(charity.isBootstrapped("a")).toBe(false);
  });
});
