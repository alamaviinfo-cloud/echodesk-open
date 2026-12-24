import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { defineComponent, h } from "vue";

import UiSelect from "~/components/ui/Select.vue";
import VolunteerWizard from "~/components/volunteers/VolunteerWizard.vue";
import VolunteerWizardStepper from "~/components/volunteers/VolunteerWizardStepper.vue";
import VolunteerConsents from "~/components/volunteers/VolunteerConsents.vue";
import type { Volunteer } from "~/types";
import { latestAdultBirthDate } from "~/utils/volunteerAge";

const Pass = defineComponent({
  props: ["open", "title", "size", "persistent"],
  render() { return h("div", this.$slots.default?.()); },
});
const UiFormField = defineComponent({
  props: ["label", "hint", "required", "error"],
  render() {
    return h("div", [this.$slots.default?.(), this.error ? h("p", { class: "field-error" }, this.error) : null]);
  },
});
const UiInput = defineComponent({
  props: ["modelValue", "type"],
  emits: ["update:modelValue"],
  render() {
    return h("input", { value: this.modelValue ?? "", onInput: (e: Event) => this.$emit("update:modelValue", (e.target as HTMLInputElement).value) });
  },
});
const UiButton = defineComponent({
  props: ["type", "loading", "disabled", "variant", "size"],
  emits: ["click"],
  render() {
    return h("button", { type: this.type ?? "button", disabled: this.disabled || this.loading, onClick: (e: Event) => this.$emit("click", e) }, this.$slots.default?.());
  },
});
const stubs = {
  UiModal: Pass,
  UiFormField,
  UiInput,
  UiTextarea: UiInput,
  UiButton,
  UiBadge: Pass,
  UiIconButton: UiButton,
  UiTagInput: true,
  UiFileUpload: true,
};

let api: { post: ReturnType<typeof vi.fn>; patch: ReturnType<typeof vi.fn>; delete: ReturnType<typeof vi.fn>; postFile: ReturnType<typeof vi.fn>; resolveError: (e: unknown) => string };

let toast: { success: ReturnType<typeof vi.fn>; error: ReturnType<typeof vi.fn> };

const saved = { id: "v-1", skills: [], languages: [], certifications: [], availability_slots: [], references: [], documents: [] };

function existing(overrides: Record<string, unknown> = {}): Volunteer {
  return {
    ...saved, first_name: "Ali", last_name: "Veli", email: "ali@example.org", phone: "0555", gender: "male", interests: [],
    date_of_birth: null,
    national_id_number: "", allergies: "", medical_conditions: "", accessibility_needs: "", dietary_restrictions: "", notes_internal: "",
    motivation: "Yardım", volunteer_type: "continuous", possible_roles: [], teams: [], assignments: [],
    nationality: "", address_line1: "", address_line2: "", city: "", state: "", postcode: "", country: "",
    emergency_contact_name: "", emergency_contact_relation: "", emergency_contact_phone: "", emergency_contact_email: "",
    availability_frequency: "", hours_per_week_min: null, hours_per_week_max: null, willing_to_travel: false,
    travel_radius_km: null, commitment_months: null, background_check_status: "not_required", previous_experience: "",
    ...overrides,
  } as unknown as Volunteer;
}

beforeEach(() => {
  api = {
    post: vi.fn(() => Promise.resolve(saved)),
    patch: vi.fn(() => Promise.resolve(saved)),
    delete: vi.fn(),
    postFile: vi.fn(),
    resolveError: String,
  };
  const g = globalThis as unknown as Record<string, unknown>;
  g.useApi = () => api;
  toast = { success: vi.fn(), error: vi.fn() };
  g.useToast = () => toast;
  g.useCharity = () => ({ hasPermission: () => true });
});

async function mountOpen(volunteer: Volunteer = existing()) {
  const wrapper = mount(VolunteerWizard, {
    props: { charityId: "c-1", open: false, volunteer },
    global: { stubs, components: { UiSelect, VolunteerWizardStepper, VolunteerConsents } },
  });
  await wrapper.setProps({ open: true });
  return wrapper;
}

async function goToLastStep(wrapper: Awaited<ReturnType<typeof mountOpen>>) {
  for (let step = 0; step < 10 && wrapper.find('[data-testid="wizard-next"]').exists(); step++) {
    await wrapper.find('[data-testid="wizard-next"]').trigger("click");
    await flushPromises();
  }
}

const stepTitle = (w: ReturnType<typeof mount>) => w.find('[data-testid="step-title"]').text();

describe("VolunteerWizard", () => {
  it("validates the current step before moving on, with inline errors", async () => {
    const wrapper = await mountOpen();
    await wrapper.find('[data-testid="wizard-first-name"]').setValue("");
    await wrapper.find('[data-testid="wizard-email"]').setValue("not-an-email");
    await wrapper.find('[data-testid="wizard-next"]').trigger("click");
    await flushPromises();

    expect(stepTitle(wrapper)).toBe("volunteers.stepGroup.identity");
    const errors = wrapper.findAll(".field-error").map((e) => e.text());
    expect(errors).toEqual(expect.arrayContaining(["volunteers.errors.firstNameRequired", "volunteers.errors.emailInvalid"]));

    await wrapper.find('[data-testid="wizard-first-name"]').setValue("Ali");
    await wrapper.find('[data-testid="wizard-email"]').setValue("ali@example.org");
    await wrapper.find('[data-testid="wizard-next"]').trigger("click");
    await flushPromises();
    expect(stepTitle(wrapper)).toBe("volunteers.stepGroup.addressEmergency");
  });

  it("is filled with the volunteer when it is created already open (the page loads it on the first click)", async () => {
    const wrapper = mount(VolunteerWizard, {
      props: { charityId: "c-1", open: true, volunteer: existing() },
      global: { stubs, components: { UiSelect, VolunteerWizardStepper, VolunteerConsents } },
    });
    await flushPromises();
    expect((wrapper.find('[data-testid="wizard-first-name"]').element as HTMLInputElement).value).toBe(existing().first_name);
  });

  it("shows a single step counter", async () => {
    const wrapper = await mountOpen();
    expect(wrapper.findAll('[data-testid="step-counter"]')).toHaveLength(1);
  });

  it("adds a typed but not-yet-added skill and language on submit", async () => {
    const wrapper = await mountOpen();
    await wrapper.find('[data-testid="skill-draft"]').setValue("First aid");
    await wrapper.find('[data-testid="language-draft"]').setValue("Arabic");
    await goToLastStep(wrapper);
    await wrapper.find('[data-testid="wizard-submit"]').trigger("click");
    await flushPromises();

    expect(api.post).toHaveBeenCalledWith("/charities/c-1/volunteers/v-1/skills", expect.objectContaining({ name: "First aid" }));
    expect(api.post).toHaveBeenCalledWith("/charities/c-1/volunteers/v-1/languages", expect.objectContaining({ language: "Arabic" }));
    expect(api.patch.mock.calls[0]![0]).toBe("/charities/c-1/volunteers/v-1");
    expect(wrapper.emitted("saved")).toHaveLength(1);
  });

  it("doesn't erase withheld sensitive fields when someone without view_sensitive edits", async () => {
    (globalThis as unknown as Record<string, unknown>).useCharity = () => ({
      hasPermission: (code: string) => code !== "volunteers.view_sensitive",
    });
    const wrapper = await mountOpen();

    // Sensitive inputs are hidden without volunteers.view_sensitive so typed data is never silently dropped.
    for (const testId of [
      "wizard-national-id",
      "wizard-health-section",
      "wizard-allergies",
      "wizard-medical-conditions",
      "wizard-accessibility-needs",
      "wizard-dietary-restrictions",
      "wizard-notes-internal",
    ]) {
      expect(wrapper.find(`[data-testid="${testId}"]`).exists()).toBe(false);
    }
    // verify_dob is still granted in this test, so DOB remains visible.
    expect(wrapper.find('[data-testid="wizard-dob"]').exists()).toBe(true);

    await goToLastStep(wrapper);
    await wrapper.find('[data-testid="wizard-submit"]').trigger("click");
    await flushPromises();

    const [url, body] = api.patch.mock.calls[0] as unknown as [string, Record<string, unknown>];
    expect(url).toBe("/charities/c-1/volunteers/v-1");
    expect(body).toMatchObject({ first_name: "Ali", motivation: "Yardım" });
    for (const field of ["national_id_number", "allergies", "medical_conditions", "accessibility_needs", "dietary_restrictions", "notes_internal"]) {
      expect(body).not.toHaveProperty(field);
    }
  });

  it("shows and submits the sensitive fields when the editor has view_sensitive", async () => {
    const wrapper = await mountOpen(existing({
      date_of_birth: "1990-05-04", national_id_number: "12345678901", allergies: "Polen", notes_internal: "İç not",
    }));

    for (const testId of [
      "wizard-dob",
      "wizard-national-id",
      "wizard-allergies",
      "wizard-medical-conditions",
      "wizard-accessibility-needs",
      "wizard-dietary-restrictions",
      "wizard-notes-internal",
    ]) {
      expect(wrapper.find(`[data-testid="${testId}"]`).exists()).toBe(true);
    }

    await wrapper.find('[data-testid="wizard-allergies"]').setValue("Fıstık");
    await wrapper.find('[data-testid="wizard-notes-internal"]').setValue("Güncel not");
    await goToLastStep(wrapper);
    await wrapper.find('[data-testid="wizard-submit"]').trigger("click");
    await flushPromises();

    const [, body] = api.patch.mock.calls[0] as unknown as [string, Record<string, unknown>];
    expect(body).toMatchObject({ national_id_number: "12345678901", allergies: "Fıstık", notes_internal: "Güncel not" });
  });

  it("refuses an under-18 date of birth on the first step (decision 6), its picker capped at 18 years ago", async () => {
    const wrapper = await mountOpen();
    const dob = wrapper.find('[data-testid="wizard-dob"]');
    expect(dob.attributes("max")).toBe(latestAdultBirthDate());
    const tooYoung = new Date();
    tooYoung.setFullYear(tooYoung.getFullYear() - 17);
    await dob.setValue(`${tooYoung.getFullYear()}-01-01`);
    await wrapper.find('[data-testid="wizard-next"]').trigger("click");
    await flushPromises();
    expect(stepTitle(wrapper)).toBe("volunteers.stepGroup.identity");
    expect(wrapper.findAll(".field-error").map((e) => e.text())).toEqual(["volunteers.errors.underMinimumAge"]);

    await dob.setValue("1990-05-04");
    await wrapper.find('[data-testid="wizard-next"]').trigger("click");
    await flushPromises();
    expect(stepTitle(wrapper)).toBe("volunteers.stepGroup.addressEmergency");
  });

  it("marks the date of birth and goes back to the first step when the server refuses it as under 18", async () => {
    api.patch = vi.fn(() => Promise.reject({ status: 400, detail: "error.volunteers.under_minimum_age" }));
    const wrapper = await mountOpen();
    await wrapper.find('[data-testid="wizard-dob"]').setValue("1990-05-04");
    await goToLastStep(wrapper);
    await wrapper.find('[data-testid="wizard-submit"]').trigger("click");
    await flushPromises();

    expect(api.patch.mock.calls[0]![1]).toMatchObject({ date_of_birth: "1990-05-04" });
    expect(stepTitle(wrapper)).toBe("volunteers.stepGroup.identity");
    expect(wrapper.findAll(".field-error").map((e) => e.text())).toEqual(["volunteers.errors.underMinimumAge"]);
    expect(toast.error).not.toHaveBeenCalled();
    expect(wrapper.emitted("saved")).toBeUndefined();

    await wrapper.find('[data-testid="wizard-dob"]').setValue("1990-05-05");
    expect(wrapper.findAll(".field-error")).toHaveLength(0);
  });

  it("shows an uploaded document without a link when the server blanked file_url, never an empty href", async () => {
    const wrapper = await mountOpen(existing({
      documents: [
        { id: "d-1", category: "resume", description: "CV", file_url: "" },
        { id: "d-2", category: "id", description: "Passport", file_url: "http://x/api/v1/private-files/t" },
      ],
    }));
    expect(wrapper.findAll('[data-testid="document-nolink"]').map((n) => n.text())).toEqual(["CV"]);
    expect(wrapper.findAll('[data-testid="document-link"]').map((n) => n.attributes("href"))).toEqual(["http://x/api/v1/private-files/t"]);
    expect(wrapper.find('a[href=""]').exists()).toBe(false);
  });

  it("hides date of birth and omits it from PATCH when editor lacks both view_sensitive and verify_dob", async () => {
    (globalThis as unknown as Record<string, unknown>).useCharity = () => ({
      hasPermission: (code: string) => code !== "volunteers.view_sensitive" && code !== "volunteers.verify_dob",
    });
    const wrapper = await mountOpen();
    expect(wrapper.find('[data-testid="wizard-dob"]').exists()).toBe(false);
    await goToLastStep(wrapper);
    await wrapper.find('[data-testid="wizard-submit"]').trigger("click");
    await flushPromises();

    const [, body] = api.patch.mock.calls[0] as unknown as [string, Record<string, unknown>];
    expect(body).not.toHaveProperty("date_of_birth");
  });
});

describe("VolunteerWizard stale save (HG9)", () => {
  it("sends the opened version and keeps the wizard open when the stale-save question is closed", async () => {
    const choose = vi.fn(() => null);
    (globalThis as Record<string, unknown>).__choose = choose;
    api.patch.mockRejectedValueOnce({ status: 409, detail: "error.conflict.stale" });
    try {
      const wrapper = await mountOpen(existing({ updated_at: "2026-12-14T09:00:00Z" }));
      await goToLastStep(wrapper);
      await wrapper.find('[data-testid="wizard-submit"]').trigger("click");
      await flushPromises();
      expect(api.patch).toHaveBeenCalledOnce();
      expect(api.patch.mock.calls[0]![2]).toEqual({ "If-Match": '"2026-12-14T09:00:00Z"' });
      expect(choose).toHaveBeenCalledOnce();
      expect(wrapper.emitted("saved")).toBeUndefined();
      expect(wrapper.find('[data-testid="wizard-submit"]').exists()).toBe(true);
    } finally {
      delete (globalThis as Record<string, unknown>).__choose;
    }
  });
});
