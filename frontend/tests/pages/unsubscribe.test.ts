import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { defineComponent, h } from "vue";
import Unsubscribe from "~/pages/unsubscribe/[token].vue";

const Slot = defineComponent({ render() { return h("div", this.$slots.default?.()); } });
const Button = defineComponent({ emits: ["click"], render() { return h("button", { onClick: () => this.$emit("click") }, this.$slots.default?.()); } });

const answer = (status: number, unsubscribed = false) => ({
  ok: status < 400, status, json: async () => ({ charity_name: "Example Foundation", unsubscribed }),
});

async function open(...answers: unknown[]) {
  const fetch = vi.fn();
  for (const one of answers) fetch.mockResolvedValueOnce(one);
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("useHead", () => {});
  vi.stubGlobal("useRoute", () => ({ params: { token: "a/b" }, query: {} }));
  const wrapper = mount(Unsubscribe, {
    global: { stubs: { ApplyShell: Slot, UiCard: Slot, UiButton: Button, UiSkeletonList: true, UiErrorState: true, UiStatusRing: true } },
  });
  await flushPromises();
  return { wrapper, fetch };
}

describe("unsubscribe from reminder e-mails", () => {
  beforeEach(() => vi.unstubAllGlobals());

  it("only asks when the link is opened, and stops the reminders when the person confirms", async () => {
    const { wrapper, fetch } = await open(answer(200), answer(200, true));
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(fetch.mock.calls[0]).toEqual(["http://localhost:8000/api/v1/public/auto-notifications/unsubscribe/a%2Fb", { method: "GET" }]);
    expect(wrapper.find("[data-testid=unsubscribe-done]").exists()).toBe(false);
    await wrapper.get("[data-testid=unsubscribe-confirm]").trigger("click");
    await flushPromises();
    expect(fetch.mock.calls[1]?.[1]).toEqual({ method: "POST" });
    expect(wrapper.find("[data-testid=unsubscribe-done]").exists()).toBe(true);
  });

  it("says that a bad link does not work and offers no button", async () => {
    const { wrapper } = await open(answer(404));
    expect(wrapper.text()).toContain("unsubscribe.notFoundTitle");
    expect(wrapper.find("[data-testid=unsubscribe-confirm]").exists()).toBe(false);
  });

  it("keeps the button when confirming fails", async () => {
    const { wrapper } = await open(answer(200), answer(429));
    await wrapper.get("[data-testid=unsubscribe-confirm]").trigger("click");
    await flushPromises();
    expect(wrapper.get("[data-testid=unsubscribe-problem]").text()).toBe("unsubscribe.tooMany");
    expect(wrapper.find("[data-testid=unsubscribe-confirm]").exists()).toBe(true);
  });
});
