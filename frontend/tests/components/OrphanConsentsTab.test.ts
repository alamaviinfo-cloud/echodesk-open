import { beforeEach, describe, expect, it } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import OrphanConsentsTab from "~/components/orphans/OrphanConsentsTab.vue";
import { detailMount, makeConsent, stubDetailNuxt, type DetailNuxt } from "../utils/orphanDetailFixtures";

let nuxt: DetailNuxt;
const CONSENTS = [
  makeConsent({ id: "k-1", child_age_band: "12_plus", child_assent: "given" }),
  makeConsent({ id: "k-2", purpose: "image_use", child_age_band: "", assent_warning: "age_unknown", in_force: true }),
  makeConsent({ id: "k-3", purpose: "transfer_abroad", child_age_band: "7_11", assent_warning: "age_estimated", child_assent: "refused", in_force: false }),
];

async function render(birth = { date: "2016-03-14", estimated: true }) {
  const wrapper = mount(OrphanConsentsTab, { props: { orphanId: "o-1", canEdit: true, birth }, ...detailMount });
  await flushPromises();
  return wrapper;
}

describe("OrphanConsentsTab", () => {
  beforeEach(() => {
    nuxt = stubDetailNuxt(["orphans.program", "orphans.edit"]);
    nuxt.api.get.mockResolvedValue(CONSENTS);
  });

  it("shows each consent's age band and whether it holds", async () => {
    const wrapper = await render();
    expect(nuxt.api.get).toHaveBeenCalledWith("/charities/c-1/orphans/o-1/consents");
    expect(wrapper.find("[data-testid=consent-k-1]").text()).toContain("orphans.consents.assents.given (orphans.consents.bands.12_plus)");
    expect(wrapper.find("[data-testid=consent-k-3]").text()).toContain("orphans.consents.notInForce");
  });

  it("says why a consent's age band may be wrong", async () => {
    const wrapper = await render();
    expect(wrapper.find("[data-testid=consent-k-1] [data-testid=consent-warning]").exists()).toBe(false);
    expect(wrapper.find("[data-testid=consent-k-2] [data-testid=consent-warning]").text()).toBe("orphans.consents.warnings.age_unknown");
    expect(wrapper.find("[data-testid=consent-k-3] [data-testid=consent-warning]").text()).toBe("orphans.consents.warnings.age_estimated");
  });

  it("hands the file's birth date to the new consent window", async () => {
    const wrapper = await render({ date: null, estimated: false } as never);
    await wrapper.find("[data-testid=consent-add]").trigger("click");
    expect(wrapper.find("[data-testid=consent-age-warning]").text()).toBe("orphans.consents.check.ageUnknown");
  });
});
