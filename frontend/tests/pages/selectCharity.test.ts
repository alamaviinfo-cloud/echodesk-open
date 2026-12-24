import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";
import { useMyCharities } from "~/composables/useMyCharities";
import SelectCharity from "~/pages/auth/select-charity.vue";

// A server normally holds one organization: the person lands in it. Several are possible through a server setting.

const ONE = { id: "c-1", name: "Example Foundation" };
const TWO = { id: "c-2", name: "Second Example" };
const Slot = defineComponent({ render() { return h("div", this.$slots.default?.()); } });

function setup(charities: unknown[] | Error, redirect?: string) {
  const g = globalThis as Record<string, any>;
  const api = {
    get: vi.fn(async (path: string) => {
      if (path !== "/charities") return { permissions: ["tasks.view"] };
      if (charities instanceof Error) throw charities;
      return charities;
    }),
    resolveError: String,
  };
  const charity = { current: ref(null), setCurrent: vi.fn(), setPermissions: vi.fn() };
  g.navigateTo = vi.fn();
  g.useApi = () => api;
  g.useCharity = () => charity;
  g.useMyCharities = useMyCharities;
  g.useToast = () => ({ error: vi.fn() });
  g.usePageTitle = () => {};
  g.useRoute = () => ({ path: "/auth/select-charity", params: {}, query: redirect ? { redirect } : {} });
  const wrapper = mount(SelectCharity, {
    global: { stubs: { UiCard: Slot, UiButton: Slot, UiSkeletonList: true, UiErrorState: true, UiSpinner: true, AuthLocaleSwitch: true } },
  });
  return { wrapper, api, charity, navigateTo: g.navigateTo };
}

describe("landing after sign-in", () => {
  beforeEach(() => vi.clearAllMocks());

  it("takes a person with one organization straight in, with their permissions, to the page they asked for", async () => {
    const { wrapper, api, charity, navigateTo } = setup([ONE], "/tasks");
    await flushPromises();
    expect(charity.setCurrent).toHaveBeenCalledWith(ONE);
    expect(api.get).toHaveBeenCalledWith("/rbac/charities/c-1/my-permissions");
    expect(charity.setPermissions).toHaveBeenCalledWith({ permissions: ["tasks.view"] });
    expect(navigateTo).toHaveBeenCalledWith("/tasks");
    expect(wrapper.text()).not.toContain("charity.selectHint");
  });

  it("tells a person without an organization to ask their administrator and offers nothing to create", async () => {
    const { wrapper, navigateTo } = setup([]);
    await flushPromises();
    expect(wrapper.get('[data-testid="no-organization"]').text()).toContain("charity.noCharitiesHint");
    expect(wrapper.findAll("form, input, a")).toHaveLength(0);
    expect(navigateTo).not.toHaveBeenCalled();
  });

  it("asks a person with several and opens the one they pick", async () => {
    const { wrapper, charity, navigateTo } = setup([ONE, TWO]);
    await flushPromises();
    expect(charity.setCurrent).not.toHaveBeenCalled();
    await wrapper.findAll("li button")[1]!.trigger("click");
    await flushPromises();
    expect(charity.setCurrent).toHaveBeenCalledWith(TWO);
    expect(navigateTo).toHaveBeenCalledOnce();
  });
});

describe("the organization switcher", () => {
  it("shows only for several organizations, stays hidden when the list cannot be read, and asks again after joining", async () => {
    const answers: unknown[] = [[ONE], [ONE, TWO]];
    const api = { get: vi.fn(async () => { if (!answers.length) throw new Error("offline"); return answers.shift(); }) };
    (globalThis as Record<string, unknown>).useApi = () => api;
    const mine = useMyCharities();
    await mine.ensure();
    await mine.ensure();
    expect(api.get).toHaveBeenCalledOnce();
    expect(mine.several.value).toBe(false);
    mine.forget();
    await mine.ensure();
    expect(mine.several.value).toBe(true);
    mine.forget();
    await mine.ensure();
    expect(mine.several.value).toBe(false);
  });
});
