import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { defineComponent, h, reactive } from "vue";

import UiTabs from "~/components/ui/Tabs.vue";
import HouseholdDetail from "~/pages/beneficiaries/households/[id].vue";
import type { BeneficiaryHousehold } from "~/types";
import { recordStubs } from "../utils/recordStubs";

const UiButton = defineComponent({
  props: ["variant", "size", "label", "loading"],
  emits: ["click"],
  render() { return h("button", { type: "button", onClick: (e: Event) => this.$emit("click", e) }, this.$slots.default?.()); },
});
const stubs = {
  ...recordStubs,
  UiButton,
  UiIconButton: UiButton,
  UiSkeleton: true,
  UiSkeletonList: true,
  UiErrorState: true,
  HouseholdFormModal: true,
  HouseholdAssessmentsSection: true,
  HouseholdTimeline: true,
  HouseholdDeleteButton: true,
  teleport: true,
};

const record = {
  id: "h-1", code: "H-1", head_name: "Fatma Örnek", phone: "", email: "", address: "", notes: "", income_level: "",
  shelter_type: "rented", family_size: 4, is_refugee: false, female_headed: false, city: "Örnekşehir", district: "Merkez",
  community: "", country: "TR", status: "registered", member_count: 1, created_at: "", updated_at: "2026-12-19T10:00:00Z",
  sensitive_hidden: true,
  members: [{ id: "b-1", full_name: "Ali Örnek", is_head: true, relation: "", age: 40 }],
} as unknown as BeneficiaryHousehold;

let api: { get: ReturnType<typeof vi.fn>; patch: ReturnType<typeof vi.fn>; resolveError: (e: unknown) => string };
let permissions: string[];

beforeEach(() => {
  permissions = ["beneficiaries.view", "beneficiaries.edit"];
  api = {
    get: vi.fn(() => Promise.resolve({ ...record })),
    // The server's answer to a save: no members, and (as a guard) a sensitive value it should not have sent.
    patch: vi.fn((_url: string, body: Record<string, unknown>) => Promise.resolve({ ...record, ...body, members: undefined, phone: "0555", sensitive_hidden: false, updated_at: "2026-12-19T10:05:00Z" })),
    resolveError: String,
  };
  const route = reactive({ path: "/beneficiaries/households/h-1", params: { id: "h-1" }, query: {} as Record<string, string> });
  const g = globalThis as unknown as Record<string, unknown>;
  g.useApi = () => api;
  g.useToast = () => ({ success: vi.fn(() => 1), error: vi.fn(), remove: vi.fn() });
  g.useCharity = () => ({ current: ref({ id: "c-1" }), hasPermission: (code: string) => permissions.includes(code) });
  g.useModules = () => ({ hasModule: () => true });
  g.useRoute = () => route;
  g.useRouter = () => ({ push: vi.fn(), back: vi.fn(), replace: vi.fn() });
  g.usePageTitle = () => {};
  g.useConfirm = () => ({ confirm: vi.fn(), choose: vi.fn(), prompt: vi.fn() });
});

afterEach(() => vi.unstubAllGlobals());

const mountPage = () => mount(HouseholdDetail, { global: { stubs, components: { UiTabs } } });

describe("beneficiaries/households/[id].vue", () => {
  it("saves a fact in place with the version on screen and keeps hidden values and members", async () => {
    const wrapper = mountPage();
    await flushPromises();
    expect(api.get).toHaveBeenCalledWith("/charities/c-1/households/h-1");
    const city = wrapper.findAll("[data-testid=record-fact]").find((row) => row.find("dt").text() === "settings.city")!;
    await city.get("[data-testid=record-fact-edit]").trigger("click");
    await city.get("input").setValue("Örnekköy");
    await city.get("form").trigger("submit");
    await flushPromises();
    const [url, body, headers] = api.patch.mock.calls[0] as [string, Record<string, unknown>, { headers?: Record<string, string> }];
    expect(url).toBe("/charities/c-1/households/h-1");
    expect(body).toEqual({ city: "Örnekköy" });
    expect(JSON.stringify(headers)).toContain("2026-12-19T10:00:00Z");
    expect(wrapper.text()).toContain("Örnekköy");
    expect(wrapper.text()).not.toContain("0555");
    expect(wrapper.findAll("[data-testid=hidden-value]").length).toBeGreaterThan(0);
  });

  it("a viewer without beneficiaries.edit sees the facts and members but nothing opens", async () => {
    permissions = ["beneficiaries.view"];
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.find("[data-testid=household-facts]").exists()).toBe(true);
    expect(wrapper.find("[data-testid=record-fact-edit]").exists()).toBe(false);
    expect(wrapper.find("[data-testid=household-edit]").exists()).toBe(false);
  });
});
