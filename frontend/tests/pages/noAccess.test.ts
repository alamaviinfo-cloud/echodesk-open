import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { mount } from "@vue/test-utils";
import { defineComponent, h, ref } from "vue";
import en from "../../i18n/locales/en.json";

import NoAccessPage from "~/pages/no-access.vue";

const originalI18n = (globalThis as any).useI18n;
const UiButton = defineComponent({
  emits: ["click"],
  render() { return h("button", { type: "button", onClick: () => this.$emit("click") }, this.$slots.default?.()); },
});

function mountPage(query: Record<string, string>, permissions: string[] = []) {
  const g = globalThis as unknown as Record<string, unknown>;
  const hasPermission = (code: string) => permissions.includes(code);
  g.useRoute = () => ({ path: "/no-access", params: {}, query });
  g.usePageTitle = () => {};
  g.useCharity = () => ({ permissions: ref({ roles: ["Staff"], permissions }), hasPermission });
  g.usePageAccess = () => ({ canOpen: () => hasPermission("charity.view") });
  return mount(NoAccessPage, { global: { stubs: { UiButton }, mocks: { navigateTo } } });
}

const text = (key: string) => key.split(".").reduce<any>((node, part) => node?.[part], en);
const needed = (from: string) => mountPage({ from }).find("[data-testid=no-access-needed]").text();

describe("no-access page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (globalThis as any).useI18n = () => ({
      t: (key: string, params?: Record<string, string>) => (params ? `${key}(${Object.values(params).join("|")})` : text(key) ?? key),
      te: (key: string) => typeof text(key) === "string",
      locale: ref("en"),
    });
  });
  afterEach(() => {
    (globalThis as any).useI18n = originalI18n;
  });

  it("names the permission the page needs in plain words, says whom to ask and leads home", async () => {
    expect(needed("/roles")).toBe("noAccess.needs(Roles · View)");
    // Any one of several permissions opens it.
    expect(needed("/orphans/visits/collect")).toMatch(/^noAccess\.needs\(.+ · .+ or .+ · .+\)$/);
    expect(needed("/orphans/protection")).not.toMatch(/orphans|protection\)/);
    const wrapper = mountPage({ from: "/roles" });
    expect(wrapper.find("[data-testid=no-access-who]").text()).toBe(text("noAccess.whoToAsk"));
    await wrapper.find("[data-testid=no-access-back]").trigger("click");
    expect(navigateTo).toHaveBeenCalledWith("/today");
  });

  it("says a module is off, and only someone who may switch it on gets the way there", async () => {
    const staff = mountPage({ module: "orphans" });
    expect(staff.text()).toContain(`noAccess.moduleBody(${text("modules.orphans")})`);
    expect(staff.find("[data-testid=no-access-needed]").exists()).toBe(false);
    expect(staff.find("[data-testid=no-access-modules]").exists()).toBe(false);
    const admin = mountPage({ module: "orphans" }, ["charity.edit", "charity.view"]);
    await admin.find("[data-testid=no-access-modules]").trigger("click");
    expect(navigateTo).toHaveBeenCalledWith("/settings?tab=modules");
  });
});
