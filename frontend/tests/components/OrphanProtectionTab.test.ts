import { describe, expect, it } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import OrphanProtectionTab from "~/components/orphans/OrphanProtectionTab.vue";
import type { ProtectionConcern } from "~/types/orphanWorkflow";
import { detailMount, makeDetail, stubDetailNuxt } from "../utils/orphanDetailFixtures";

// Two invented records of one invented household: one about this child, one about a sibling's file.
const record = (id: string, orphanId: string) => ({
  id, household: { id: "h-1", code: "H-2026-0001" }, orphan: { id: orphanId, file_number: `YT-${id}` }, source: "manual", source_assessment_id: null,
  concern_type: "neglect", risk_level: "medium", status: "open", observed: "", actions_taken: "", reported_to_ministry: null, ministry_report_reason: "",
  reported_on: null, next_follow_up_on: null, closing_note: "", opened_by: null, opened_at: null, closed_by: null, closed_at: null,
  created_at: "2026-11-01T09:00:00Z", updated_at: "2026-11-01T09:00:00Z",
}) as ProtectionConcern;
const render = () => mount(OrphanProtectionTab, { props: { orphan: makeDetail() }, ...detailMount });

describe("OrphanProtectionTab", () => {
  it("renders nothing and asks the server nothing for someone without orphans.protection", async () => {
    const nuxt = stubDetailNuxt(["orphans.program", "orphans.edit", "orphans.decide"]);
    const wrapper = render();
    await flushPromises();
    expect(nuxt.api.get).not.toHaveBeenCalled();
    expect(wrapper.html()).toBe("<!--v-if-->");
  });

  it("lists only this child's records for an officer", async () => {
    const nuxt = stubDetailNuxt(["orphans.program", "orphans.protection"]);
    nuxt.api.get.mockResolvedValue([record("k-1", "o-1"), record("k-2", "o-9")]);
    const wrapper = render();
    await flushPromises();
    expect(nuxt.api.get).toHaveBeenCalledWith("/charities/c-1/orphans/protection");
    expect(wrapper.findAll("[data-testid=concern-card]").map((card) => card.attributes("data-concern"))).toEqual(["k-1"]);
  });
});
