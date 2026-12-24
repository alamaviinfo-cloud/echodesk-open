import { beforeEach, describe, expect, it } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import OrphanStepUpModal from "~/components/orphans/OrphanStepUpModal.vue";
import { detailMount, stubDetailNuxt, type DetailNuxt } from "../utils/orphanDetailFixtures";

let nuxt: DetailNuxt;
const LOCKED = { method: "password", unlocked_until: null };

describe("OrphanStepUpModal", () => {
  beforeEach(() => {
    nuxt = stubDetailNuxt(["orphans.program", "orphans.identity"]);
    nuxt.api.get.mockResolvedValue(LOCKED);
  });

  it("speaks of the child's identity and documents on the orphan module's own route by default", async () => {
    const wrapper = mount(OrphanStepUpModal, { props: { open: true }, ...detailMount });
    await flushPromises();
    expect(wrapper.find("[data-testid=step-up-intro]").text()).toBe("orphans.stepUp.intro");
    expect(nuxt.api.get).toHaveBeenCalledWith("/charities/c-1/orphans/step-up");
  });

  it("says what it opens, sends the password and forgets it", async () => {
    nuxt.api.post.mockResolvedValue({});
    const wrapper = mount(OrphanStepUpModal, { props: { open: true, introKey: "orphans.sectionLock.intro" }, ...detailMount });
    await flushPromises();
    expect(wrapper.find("[data-testid=step-up-intro]").text()).toBe("orphans.sectionLock.intro");
    await wrapper.find("[data-testid=step-up-password]").setValue("an-example");
    await wrapper.find("[data-testid=step-up-submit]").trigger("click");
    await flushPromises();
    expect(nuxt.api.post).toHaveBeenCalledWith("/charities/c-1/orphans/step-up", { password: "an-example" });
    expect(wrapper.emitted("verified")).toHaveLength(1);
    expect((wrapper.find("[data-testid=step-up-password]").element as HTMLInputElement).value).toBe("");
  });

  it("lets an already unlocked sign-in through without asking", async () => {
    nuxt.api.get.mockResolvedValue({ method: "password", unlocked_until: "2999-01-01T00:00:00Z" });
    const wrapper = mount(OrphanStepUpModal, { props: { open: true }, ...detailMount });
    await flushPromises();
    expect(wrapper.emitted("verified")).toHaveLength(1);
    expect(nuxt.api.post).not.toHaveBeenCalled();
  });
});
