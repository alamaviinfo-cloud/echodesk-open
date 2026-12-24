import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";
import { defineComponent, h, ref } from "vue";
import AssessmentRosterView from "~/components/assessments/AssessmentRosterView.vue";
import BeneficiaryFeedback from "~/components/beneficiaries/BeneficiaryFeedback.vue";
import VolunteerStatusTransitionModal from "~/components/volunteers/VolunteerStatusTransitionModal.vue";

// What the server refuses to someone who may not see a value is not offered to them either.

const Slot = defineComponent({ render() { return h("div", this.$slots.default?.()); } });
const g = globalThis as Record<string, any>;

function transitions(status: string, permissions: string[]) {
  g.useCharity = () => ({ hasPermission: (code: string) => permissions.includes(code) });
  const Select = defineComponent({ props: ["options"], render() { return h("ul", this.options.map((o: any) => h("li", o.value))); } });
  const wrapper = mount(VolunteerStatusTransitionModal, {
    props: { open: true, volunteer: { id: "v-1", status } as any, submit: vi.fn() },
    global: { mocks: { t: (key: string) => key }, stubs: { UiModal: Slot, UiFormField: Slot, UiSelect: Select, UiTextarea: true, UiButton: true } },
  });
  return wrapper.findAll("li").map((li) => li.text());
}

describe("volunteer status choices", () => {
  it("offers the risk status only to people who may see it", () => {
    expect(transitions("inactive", ["volunteers.view_risk"])).toEqual(["active", "risk", "leaved"]);
    expect(transitions("inactive", [])).toEqual(["active", "leaved"]);
    expect(transitions("active", [])).toEqual(["inactive", "leaved"]);
  });
});

describe("complaints marked sensitive", () => {
  it("offer no change or delete to a person who cannot read them", async () => {
    const row = {
      type: "complaint", channel: "phone", status: "new", message: "", beneficiary_name: "Example Person", household_code: "", contact_name: "",
      satisfaction: null, resolution: "", assigned_to_id: null, created_at: "2026-12-01T10:00:00Z",
    };
    const rows = [{ ...row, id: "f-1", is_sensitive: true, sensitive_hidden: true }, { ...row, id: "f-2", is_sensitive: false, sensitive_hidden: true }];
    g.useApi = () => ({
      get: vi.fn(async (path: string) => (path.includes("/feedback?") || path.endsWith("/feedback") ? { count: 2, results: rows } : path.includes("counts") ? { open: 2, resolved: 0, avg_satisfaction: null } : [])),
      resolveError: String,
    });
    g.useToast = () => ({ error: vi.fn(), success: vi.fn() });
    g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => true });
    const Modal = defineComponent({ props: ["open"], render() { return this.open ? h("div", { class: "modal" }, this.$slots.default?.()) : null; } });
    const wrapper = mount(BeneficiaryFeedback, {
      props: { charityId: "c-1", canEdit: true },
      global: {
        mocks: { t: (key: string) => key },
        stubs: {
          UiCard: Slot, UiModal: Modal, UiFormField: Slot, UiSelect: true, UiTextarea: true, UiInput: true, UiHiddenValue: true, UiErrorState: true,
          UiSkeletonList: true, EmptyState: true, PublicLinkCard: true,
          UiIconButton: defineComponent({ props: ["label"], render() { return h("button", { class: "delete" }); } }),
          UiButton: defineComponent({ render() { return h("button", this.$slots.default?.()); } }),
        },
      },
    });
    await flushPromises();
    const lines = wrapper.findAll("tbody tr");
    expect(lines.map((line) => line.findAll(".delete").length)).toEqual([0, 1]);
    await lines[0]!.get("[data-testid=feedback-open]").trigger("click");
    expect(wrapper.get(".modal").text()).not.toContain("common.save");
    await lines[1]!.get("[data-testid=feedback-open]").trigger("click");
    expect(wrapper.get(".modal").text()).toContain("common.save");
  });
});

describe("which person a roster row is", () => {
  const member = (id: string, match_status: string | null) => ({
    id, position: 0, beneficiary_id: null, match_status, candidate_ids: [], needs: [], given_name: "Example", family_name: "Person",
    birth_year: 2015, gender: "", relation: "", school_work: "", vocational_field: "",
  });
  const roster = (detail: object, decides = false) => {
    g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: () => decides });
    g.useModules = () => ({ hasModule: () => false });
    return mount(AssessmentRosterView, {
      props: { detail: { id: "a-1", household: { id: "h-1" }, hidden: [], is_latest: true, ...detail } as any },
      global: { mocks: { t: (key: string) => key }, stubs: { UiStatusBadge: { props: ["label"], template: "<i>{{ label }}</i>" }, NuxtLink: Slot, UiButton: true } },
    });
  };

  it("is not told where child files are closed to the reader: one line for the list, no state on a row", () => {
    const wrapper = roster({ links_hidden: true, members: [member("m-1", null), member("m-2", "review")] });
    expect(wrapper.findAll("[data-testid=roster-links-hidden]")).toHaveLength(1);
    expect(wrapper.findAll("i").map((badge) => badge.text())).toEqual(["assessments.roster.match.review"]);
    expect(wrapper.find("[data-testid=roster-review-m-2]").exists()).toBe(false); // may not decide
    expect(roster({ links_hidden: false, members: [member("m-1", "linked")] }).find("[data-testid=roster-links-hidden]").exists()).toBe(false);
  });

  it("says of a waiting row without a candidate that it is unclear who it is, not that someone is similar", () => {
    const waiting = { ...member("m-1", "review"), candidate_ids: ["b-1"] };
    const text = (row: object) => roster({ members: [row] }, true).get("[data-testid=roster-review-m-1] p").text();
    expect(text(waiting)).toBe("assessments.roster.reviewText");
    expect(text(member("m-1", "review"))).toBe("assessments.roster.reviewNobody");
  });
});
