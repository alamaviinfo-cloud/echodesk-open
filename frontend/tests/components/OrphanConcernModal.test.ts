import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import OrphanConcernModal from "~/components/orphans/OrphanConcernModal.vue";
import { detailMount, makeDetail, stubDetailNuxt, type DetailNuxt } from "../utils/orphanDetailFixtures";

// An invented file of an invented household.
const ROW = makeDetail({ id: "o-1", file_number: "YT-000007", full_name: "Lale Örnek", household_id: "h-1" });
let nuxt: DetailNuxt;

async function render() {
  const wrapper = mount(OrphanConcernModal, { props: { open: false, concern: null, file: null }, ...detailMount });
  await wrapper.setProps({ open: true });
  await flushPromises();
  return wrapper;
}

describe("OrphanConcernModal", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    nuxt = stubDetailNuxt(["orphans.protection", "orphans.program"]);
    nuxt.api.get.mockResolvedValue({ items: [ROW], total: 1, page: 1, view: "full" });
  });
  afterEach(() => vi.useRealTimers());

  it("searches the files as one types, once the typing stops", async () => {
    const wrapper = await render();
    const box = wrapper.get("[data-testid=concern-file-search]");
    await box.setValue("La");
    await box.setValue("Lale");
    expect(nuxt.api.get).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(300);
    await flushPromises();
    expect(nuxt.api.get).toHaveBeenCalledTimes(1);
    expect(nuxt.api.get).toHaveBeenCalledWith("/charities/c-1/orphans?q=Lale&page_size=10", undefined);
    expect(wrapper.text()).toContain("YT-000007 · Lale Örnek");
  });

  it("searches at once on Enter", async () => {
    const wrapper = await render();
    const box = wrapper.get("[data-testid=concern-file-search]");
    await box.setValue("Lale");
    await box.trigger("keydown", { key: "Enter" });
    await flushPromises();
    expect(nuxt.api.get).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(300);
    expect(nuxt.api.get).toHaveBeenCalledTimes(1);
  });
});
