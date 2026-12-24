import { afterEach, describe, expect, it } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { defineComponent, h } from "vue";
import DetailPage from "~/pages/orphans/[id].vue";
import type { TabItem } from "~/components/ui/Tabs.vue";
import type { OrphanDetail } from "~/types/orphans";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import {
  detailMount, makeDetail, makeHistory, resetDetailRoute, stubDetailNuxt, type DetailNuxt,
} from "../utils/orphanDetailFixtures";
import { makeSettings } from "../utils/orphanScreenFixtures";

/** Renders every tab at once (the real shell shows one), so no tab can fetch what the person may not see. */
const DetailShell = defineComponent({
  props: ["title", "description", "tabs", "moreTabs", "moreInPlace", "facts", "status", "icon", "backTo", "backLabel", "idPrefix", "primary"],
  setup(props, { slots }) {
    return () => {
      const tabs = [...(props.tabs as TabItem[]), ...((props.moreTabs as TabItem[] | undefined) ?? [])];
      return h("div", { "data-testid": "detail-shell", "data-tabs": tabs.map((tab) => tab.key).join(",") }, [
        h("h1", props.title as string),
        h("p", { "data-testid": "detail-next" }, props.description as string | undefined),
        h("div", { "data-testid": "detail-actions" }, slots.actions?.()),
        h("div", { "data-testid": "detail-menu" }, slots.menu?.()),
        h("div", { "data-testid": "detail-facts" }, slots.facts?.()),
        ...tabs.map((tab) => h("section", { "data-tab": tab.key }, slots[`tab-${tab.key}`]?.())),
      ]);
    };
  },
});
const PageHeader = defineComponent({ props: ["title", "description", "icon", "backTo", "backLabel"], render() { return h("h1", this.title); } });
const global = { ...detailMount.global, stubs: { ...detailMount.global.stubs, DetailShell, PageHeader } };

let nuxt: DetailNuxt;

/** Answers the page's and its tabs' GETs by address; every POST would be a protected read. */
async function mountPage(permissions: string[], file: OrphanDetail) {
  nuxt = stubDetailNuxt(permissions);
  nuxt.api.get.mockImplementation((url: string) => {
    if (url === "/charities/c-1/orphans/o-1") return Promise.resolve(file);
    if (url.endsWith("/settings")) return Promise.resolve(makeSettings());
    if (url.endsWith("/history")) return Promise.resolve(makeHistory());
    return Promise.resolve([]);
  });
  const wrapper = mount(DetailPage, { global });
  await flushPromises();
  return wrapper;
}
const urls = () => nuxt.api.get.mock.calls.map(([url]) => url as string);
const tabsOf = (wrapper: Awaited<ReturnType<typeof mountPage>>) => wrapper.find("[data-testid=detail-shell]").attributes("data-tabs")!.split(",");

function makeDecision(overrides: Partial<OrphanDecision> = {}): OrphanDecision {
  return {
    id: "d-1", orphan_id: "o-1", file_number: "YT-000007", kind: "accept_or_reject", from_status: "awaiting_decision", to_status: "",
    reason: "", note: "Ziyaret yapıldı", warnings: ["documents_missing"], outcome: "pending",
    prepared_by: { id: "u-1", name: "Ayla Deneme" }, prepared_at: "2026-11-30T09:00:00Z", decided_by: null, decided_at: null,
    decision_note: "", decide_by: null, join_waiting_list: false, can: { decide: true, cancel: false }, ...overrides,
  };
}

describe("orphan file page", () => {
  afterEach(resetDetailRoute);

  it("keeps identity and health locked for a programme member without those permissions, and never asks for them", async () => {
    const file = makeDetail({ can: { edit: true, identity: false, health: false, decide: false, settings: false } });
    const wrapper = await mountPage(["orphans.program", "orphans.edit"], file);
    expect(wrapper.find("h1").text()).toBe("Deniz Örnek");
    expect(tabsOf(wrapper)).not.toContain("health");
    expect(wrapper.find("[data-testid=orphan-identity-locked]").text()).toContain("orphans.identity.noPermission");
    expect(wrapper.find("[data-testid=identity-open]").exists()).toBe(false);
    expect(wrapper.find("[data-testid=orphan-health-tab]").exists()).toBe(false);
    // Documents are listed, their files never opened.
    expect(wrapper.find("[data-testid=doc-open]").exists()).toBe(false);
    expect(nuxt.api.post).not.toHaveBeenCalled();
    expect(urls().filter((url) => /\/(identity|health)\b/.test(url))).toEqual([]);
    // An editor prepares (submit / proposals, behind ⋯); the decision is someone else's.
    await wrapper.find("[data-testid=workflow-more]").trigger("click");
    expect(wrapper.find("[data-testid=workflow-suspend]").exists()).toBe(true);
  });

  it("offers identity and health to their holders, still asking for neither until opened", async () => {
    const wrapper = await mountPage(["orphans.program", "orphans.edit", "orphans.identity", "orphans.health", "orphans.decide"], makeDetail());
    expect(tabsOf(wrapper)).toEqual([
      "summary", "care", "education", "documents", "media", "consents", "visits", "plan", "health", "history",
    ]);
    expect(wrapper.find("[data-testid=identity-open]").exists()).toBe(true);
    expect(wrapper.find("[data-testid=health-open]").exists()).toBe(true);
    expect(nuxt.api.post).not.toHaveBeenCalled();
    expect(urls()).toContain("/charities/c-1/orphans/settings");
    expect(wrapper.find("[data-testid=orphan-workflow]").exists()).toBe(true);
  });

  it("has no protection tab, badge, count or request for anyone without orphans.protection — not even the owner's other rights", async () => {
    const all = ["orphans.program", "orphans.edit", "orphans.identity", "orphans.health", "orphans.decide", "orphans.settings", "orphans.export"];
    const wrapper = await mountPage(all, makeDetail());
    expect(tabsOf(wrapper)).not.toContain("protection");
    expect(wrapper.find("[data-testid=orphan-protection-tab]").exists()).toBe(false);
    expect(wrapper.html()).not.toContain("protection");
    expect(urls().filter((url) => url.includes("/protection"))).toEqual([]);
  });

  it("gives protection officers the Protection tab, listing only this child's records", async () => {
    const wrapper = await mountPage(["orphans.program", "orphans.protection"], makeDetail());
    expect(tabsOf(wrapper)).toContain("protection");
    expect(wrapper.find("[data-testid=orphan-protection-tab]").exists()).toBe(true);
    expect(urls()).toContain("/charities/c-1/orphans/protection");
  });

  it("shows the open decision on the file; its preparer sees the buttons disabled and why", async () => {
    const file = makeDetail({ status: "awaiting_decision", pending_decision: makeDecision({ can: { decide: false, cancel: true } }) });
    const wrapper = await mountPage(["orphans.program", "orphans.edit", "orphans.decide"], file);
    const card = wrapper.find("[data-testid=orphan-pending-decision]");
    expect(card.exists()).toBe(true);
    expect(card.find("[data-testid=decision-approve]").attributes("disabled")).toBeDefined();
    expect(card.text()).toContain("orphans.decisions.yourOwn");
    expect(card.find("[data-testid=decision-cancel]").exists()).toBe(true);
    // One decision per file: nothing else can be prepared while it is open.
    expect(wrapper.find("[data-testid=workflow-submit]").exists()).toBe(false);
  });

  it("shows every group the child is in on the summary and the care tab", async () => {
    const file = makeDetail({ father_status: "deceased", mother_status: "deceased", orphan_class: "double", classes: ["paternal", "double"] });
    const wrapper = await mountPage(["orphans.program"], file);
    const words = 'orphans.classes.double (orphans.summary.alsoIn:{"classes":"orphans.classes.paternal"})';
    expect(wrapper.find("[data-testid=fact-class]").text()).toContain(words);
    expect(wrapper.find("[data-testid=care-class]").text()).toContain(words);
  });

  it("offers deleting only a candidate or not-eligible file, after asking", async () => {
    const active = await mountPage(["orphans.program", "orphans.edit"], makeDetail());
    expect(active.find("[data-testid=orphan-delete]").exists()).toBe(false);
    const candidate = await mountPage(["orphans.program", "orphans.edit"], makeDetail({ status: "candidate" }));
    await candidate.find("[data-testid=workflow-more]").trigger("click");
    await candidate.find("[data-testid=orphan-delete]").trigger("click");
    await flushPromises();
    expect(nuxt.confirm).toHaveBeenCalledOnce();
    expect(nuxt.api.delete).toHaveBeenCalledWith("/charities/c-1/orphans/o-1");
    expect(nuxt.router.push).toHaveBeenCalledWith("/orphans");
  });

  it("a candidate's header says the next step and has one primary, the home visit; the rest waits behind ⋯", async () => {
    const wrapper = await mountPage(["orphans.program", "orphans.edit"], makeDetail({ status: "candidate", can: { ...makeDetail().can, settings: true } }));
    expect(wrapper.find("[data-testid=detail-next]").text()).toBe("orphans.workflow.next.candidate");
    const header = wrapper.find("[data-testid=detail-menu]");
    expect(header.findAll("button").map((b) => b.attributes("data-testid"))).toEqual(["workflow-visit", "workflow-more"]);
    await header.find("[data-testid=workflow-visit]").trigger("click");
    expect(nuxt.router.push).toHaveBeenCalledWith("/orphans/visits/collect?orphan=o-1");
    await header.find("[data-testid=workflow-more]").trigger("click");
    expect(header.find("[data-testid=orphan-delete]").exists()).toBe(true);
  });

  it("a file awaiting its decision keeps 'Mother remarried' in ⋯, never as the primary", async () => {
    const file = makeDetail({ status: "awaiting_decision", pending_decision: makeDecision() });
    const wrapper = await mountPage(["orphans.program", "orphans.edit", "orphans.decide"], file);
    const header = wrapper.find("[data-testid=detail-menu]");
    expect(header.find("[data-testid=workflow-mother_remarried]").exists()).toBe(false);
    await header.find("[data-testid=workflow-more]").trigger("click");
    expect(header.find("[data-testid=workflow-mother_remarried]").exists()).toBe(true);
  });

  it("goes back to the list when the file is gone", async () => {
    nuxt = stubDetailNuxt(["orphans.program"]);
    nuxt.api.get.mockRejectedValue({ detail: "error.orphans.file_not_found", status: 404 });
    mount(DetailPage, { global });
    await flushPromises();
    expect(nuxt.toast.error).toHaveBeenCalledWith("error.orphans.file_not_found");
    expect(nuxt.router.replace).toHaveBeenCalledWith("/orphans");
  });
});
