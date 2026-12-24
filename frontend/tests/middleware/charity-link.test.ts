import { describe, it, expect, vi, beforeEach } from "vitest";
import { ref } from "vue";

import charityLink from "~/middleware/charity-link.global";
import { takeRecordLink } from "~/utils/recordPanel";

const OTHER = "11111111-2222-4333-8444-555555555555";

function setup({ signedIn = true, current = "c-1", fails = false } = {}) {
  const g = globalThis as any;
  const charity = {
    current: ref({ id: current }),
    load: vi.fn(async (id: string) => {
      if (fails) throw { status: 403 };
      charity.current.value = { id };
    }),
  };
  g.navigateTo = vi.fn((to: unknown) => to);
  g.abortNavigation = vi.fn(() => false);
  g.useAuth = () => ({ isAuthenticated: ref(signedIn) });
  g.useCharity = () => charity;
  return { charity, navigate: g.navigateTo };
}

const run = (to: Record<string, unknown>) => (charityLink as any)({ hash: "", ...to });

describe("charity link middleware", () => {
  beforeEach(() => vi.clearAllMocks());

  it("switches to the linked charity, then drops the parameter", async () => {
    const { charity, navigate } = setup();
    await run({ path: "/tasks", query: { charity: OTHER, tab: "all" } });
    // One bootstrap request brings the organization, permissions, modules and unread count.
    expect(charity.load).toHaveBeenCalledWith(OTHER);
    expect(navigate).toHaveBeenCalledWith({ path: "/tasks", query: { tab: "all" }, hash: "" }, { replace: true });
  });

  it("only drops the parameter when it is already the current charity or no longer reachable", async () => {
    let ctx = setup({ current: OTHER });
    await run({ path: "/today", query: { charity: OTHER } });
    expect(ctx.charity.load).not.toHaveBeenCalled();
    expect(ctx.navigate).toHaveBeenCalledWith({ path: "/today", query: {}, hash: "" }, { replace: true });

    ctx = setup({ fails: true });
    await run({ path: "/today", query: { charity: OTHER } });
    expect(ctx.charity.load).toHaveBeenCalledWith(OTHER);
    expect(ctx.charity.current.value).toEqual({ id: "c-1" });
    expect(ctx.navigate).toHaveBeenCalled();
  });

  it("ignores other pages, bad ids and signed-out visitors", async () => {
    const { navigate } = setup({ signedIn: false });
    await run({ path: "/today", query: { charity: OTHER } });
    setup();
    await run({ path: "/today", query: {} });
    await run({ path: "/today", query: { charity: "not-a-uuid" } });
    expect(navigate).not.toHaveBeenCalled();
    expect((globalThis as any).navigateTo).not.toHaveBeenCalled();
  });

  it("claims a linked record for the linked charity during the switch, and drops it when the switch fails", async () => {
    const { charity, navigate } = setup();
    let claimed = false;
    charity.load.mockImplementation(async (id: string) => {
      claimed = takeRecordLink(id, "/volunteers", "item", "x1");
      charity.current.value = { id };
    });
    // A link written in capitals names the same charity.
    await run({ path: "/volunteers", query: { charity: OTHER.toUpperCase(), item: "x1" } });
    expect(charity.load).toHaveBeenCalledWith(OTHER);
    expect(claimed).toBe(true);
    expect(navigate).toHaveBeenCalledWith({ path: "/volunteers", query: { item: "x1" }, hash: "" }, { replace: true });
    // Spent: nothing later reads it as a claim.
    expect(takeRecordLink(OTHER, "/volunteers", "item", "x1")).toBe(false);

    const failed = setup({ fails: true });
    await run({ path: "/volunteers", query: { charity: OTHER, item: "x1", tab: "list" } });
    expect(takeRecordLink(OTHER, "/volunteers", "item", "x1")).toBe(false);
    // The person stayed in their charity: its own record with the same id is not opened in place of the linked one.
    expect(failed.navigate).toHaveBeenCalledWith({ path: "/volunteers", query: { tab: "list" }, hash: "" }, { replace: true });
  });
});
