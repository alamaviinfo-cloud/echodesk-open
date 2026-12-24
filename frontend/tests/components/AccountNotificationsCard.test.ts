import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";
import AccountNotificationsCard from "~/components/account/AccountNotificationsCard.vue";

const Slot = defineComponent({ render() { return h("div", this.$slots.default?.()); } });
const Switch = defineComponent({
  props: ["checked", "testid"], emits: ["change"],
  render() { return h("button", { "data-testid": this.testid, "aria-checked": String(this.checked), onClick: () => this.$emit("change") }); },
});

async function open(put: () => Promise<unknown>) {
  const g = globalThis as Record<string, any>;
  const api = {
    get: vi.fn(async () => [{ group: "work", email: false }, { group: "legal", email: true }]), put: vi.fn(put), resolveError: String,
  };
  const error = vi.fn();
  g.useApi = () => api;
  g.useCharity = () => ({ current: ref({ id: "c-1" }) });
  g.useToast = () => ({ error });
  const wrapper = mount(AccountNotificationsCard, { global: { stubs: { UiCard: Slot, UiSwitch: Switch, UiSkeletonList: true, UiErrorState: true } } });
  await flushPromises();
  return { wrapper, api, error, work: () => wrapper.get("[data-testid=account-notify-work]") };
}

describe("daily e-mail preferences", () => {
  it("saves one group at once and leaves the others out of the request", async () => {
    const { api, work } = await open(async () => []);
    await work().trigger("click");
    await flushPromises();
    expect(api.put).toHaveBeenCalledWith("/charities/c-1/notification-preferences", [{ group: "work", email: true }]);
    expect(work().attributes("aria-checked")).toBe("true");
  });

  it("puts the switch back when saving fails", async () => {
    const { work, error } = await open(async () => { throw new Error("offline"); });
    await work().trigger("click");
    await flushPromises();
    expect(work().attributes("aria-checked")).toBe("false");
    expect(error).toHaveBeenCalled();
  });
});
