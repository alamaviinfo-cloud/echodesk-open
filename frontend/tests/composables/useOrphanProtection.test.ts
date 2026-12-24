import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { useOrphanProtection } from "~/composables/useOrphanProtection";

function stub(permissions: string[]) {
  const api = { get: vi.fn(async (_url: string) => []), post: vi.fn(async (_url: string, _body?: unknown) => ({})), patch: vi.fn(async () => ({})) };
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: (p: string) => permissions.includes(p) });
  return api;
}

describe("useOrphanProtection", () => {
  it("is allowed only to orphans.protection holders", () => {
    stub(["orphans.program", "orphans.decide"]);
    expect(useOrphanProtection().allowed()).toBe(false);
    stub(["orphans.protection"]);
    expect(useOrphanProtection().allowed()).toBe(true);
  });

  it("talks only to the sealed track's routes", async () => {
    const api = stub(["orphans.protection"]);
    const p = useOrphanProtection();
    await p.list();
    await p.list("open");
    await p.get("k-1");
    await p.accessLog({ concernId: "k-1", limit: 20 });
    await p.update("k-1", { open: true });
    await p.followUp("k-1", { happened_on: "2026-12-01", note: "Called" });
    await p.close("k-1", { reported_to_ministry: false, ministry_report_reason: "Not needed", closing_note: "" });
    await p.reopen("k-1");
    expect(api.get.mock.calls.map(([url]) => url)).toEqual([
      "/charities/c-1/orphans/protection",
      "/charities/c-1/orphans/protection?status=open",
      "/charities/c-1/orphans/protection/k-1",
      "/charities/c-1/orphans/protection/access-log?concern_id=k-1&limit=20",
    ]);
    expect(api.patch).toHaveBeenCalledWith("/charities/c-1/orphans/protection/k-1", { open: true });
    expect(api.post.mock.calls.map(([url]) => url)).toEqual([
      "/charities/c-1/orphans/protection/k-1/follow-ups",
      "/charities/c-1/orphans/protection/k-1/close",
      "/charities/c-1/orphans/protection/k-1/reopen",
    ]);
  });
});
