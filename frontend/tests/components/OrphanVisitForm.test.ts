import { beforeEach, describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import OrphanVisitForm from "~/components/orphans/OrphanVisitForm.vue";
import type { VisitFileOption } from "~/types/orphanWorkflow";
import { todayIso } from "~/utils/date";
import { emptyVisitForm, type VisitFormState } from "~/utils/orphanVisits";
import { detailMount, stubDetailNuxt } from "../utils/orphanDetailFixtures";
import { declaredName } from "../utils/declaredName";

// Two invented files of an invented field worker: a candidate (intake visit next) and an active file.
const FILES: VisitFileOption[] = [
  { id: "o-1", file_number: "YT-000007", full_name: "Deniz Örnek", next_visit_date: null, status: "candidate" },
  { id: "o-2", file_number: "YT-000008", full_name: "Ece Deneme", next_visit_date: "2027-01-10", status: "active" },
];
const mountOptions = { ...detailMount, global: { ...detailMount.global, stubs: { ...detailMount.global.stubs, AssessmentGpsButton: true } } };
const render = (initial: VisitFormState) => mount(OrphanVisitForm, { props: { initial, files: FILES, submitting: false, serverError: "" }, ...mountOptions });
const child = (wrapper: ReturnType<typeof render>) => wrapper.find("select[data-testid=visit-child], [data-testid=visit-child] select");
const chip = (wrapper: ReturnType<typeof render>, group: string, value: string) => wrapper.find(`[data-testid=${group}] input[data-value=${value}]`);
const submitted = (wrapper: ReturnType<typeof render>) => wrapper.emitted("submit")?.[0]?.[0] as VisitFormState | undefined;

beforeEach(() => {
  stubDetailNuxt(["orphans.program", "orphans.edit"]);
});

describe("OrphanVisitForm", () => {
  it("sends nothing without a child; picking one suggests its visit kind and sends a copy of the form", async () => {
    const wrapper = render(emptyVisitForm(todayIso()));
    await wrapper.find("[data-testid=visit-send]").trigger("click");
    expect(wrapper.emitted("submit")).toBeUndefined();
    expect(wrapper.text()).toContain("orphans.visits.errors.childRequired");

    await child(wrapper).setValue("o-1");
    expect((chip(wrapper, "visit-kind", "intake").element as HTMLInputElement).checked).toBe(true);
    await chip(wrapper, "visit-child-seen", "yes").trigger("click");
    await wrapper.find("[data-testid=visit-send]").trigger("click");
    expect(submitted(wrapper)).toMatchObject({ orphan_id: "o-1", kind: "intake", outcome: "done", child_seen: "yes" });
    expect(wrapper.emitted("dirty")?.at(-1)).toEqual([true]);
  });

  it("asks for the coded reason of a visit not made and hides the findings", async () => {
    const wrapper = render(emptyVisitForm(todayIso(), "o-2"));
    await chip(wrapper, "visit-outcome", "not_possible").trigger("click");
    expect(wrapper.find("[data-testid=visit-child-seen]").exists()).toBe(false);
    expect(wrapper.find("[data-testid=visit-wellbeing]").exists()).toBe(false);
    await wrapper.find("[data-testid=visit-send]").trigger("click");
    expect(wrapper.emitted("submit")).toBeUndefined();
    expect(wrapper.text()).toContain("orphans.visits.errors.reasonRequired");
    await chip(wrapper, "visit-reason", "family_moved").trigger("click");
    await wrapper.find("[data-testid=visit-send]").trigger("click");
    expect(submitted(wrapper)).toMatchObject({ outcome: "not_possible", not_possible_reason: "family_moved" });
  });

  it("asks for all six wellbeing areas once the form is switched on, and says it is not part of the score", async () => {
    const wrapper = render(emptyVisitForm(todayIso(), "o-2"));
    await wrapper.find("[data-testid=visit-wellbeing]").setValue(true);
    expect(wrapper.find("[data-testid=wellbeing-score-note]").exists()).toBe(true);
    // Who sees the health values: said once on the form, and beside the visit's health field.
    expect(wrapper.find("[data-testid=wellbeing-health-who]").text()).toBe("orphans.wellbeing.healthWho");
    expect(wrapper.text()).toContain("orphans.visits.healthWho");
    await chip(wrapper, "wellbeing-nutrition", "3").trigger("click");
    await wrapper.find("[data-testid=visit-send]").trigger("click");
    expect(wrapper.emitted("submit")).toBeUndefined();
    expect(wrapper.text()).toContain("orphans.visits.errors.wellbeingIncomplete");
  });

  it("names every radio by its visible words, never its code", async () => {
    const wrapper = render(emptyVisitForm(todayIso(), "o-2"));
    await wrapper.find("[data-testid=visit-wellbeing]").setValue(true);
    const radios = wrapper.findAll("input[type=radio]").map((radio) => radio.element as HTMLInputElement);
    expect(radios.length).toBeGreaterThan(24);
    for (const radio of radios) {
      expect(declaredName(radio)).toBe(radio.closest("label")!.textContent!.trim());
      expect(declaredName(radio)).not.toBe(radio.value);
    }
    expect(declaredName(chip(wrapper, "visit-kind", "intake").element)).toBe("orphans.visits.kinds.intake");
    expect(declaredName(chip(wrapper, "visit-child-seen", "yes").element)).toBe("orphans.visits.yes");
    expect(declaredName(wrapper.get('[data-testid=wellbeing-health] input[data-value="1"]').element)).toBe("orphans.wellbeing.levels.1");
  });

  it("keeps the keys of a refused visit for the same child, and takes new ones for another child", async () => {
    const initial = emptyVisitForm(todayIso(), "o-2");
    const wrapper = render(initial);
    await child(wrapper).setValue("o-1");
    await child(wrapper).setValue("o-2");
    await wrapper.find("[data-testid=visit-send]").trigger("click");
    expect(submitted(wrapper)).toMatchObject({ client_uuid: initial.client_uuid, wellbeing_uuid: initial.wellbeing_uuid });

    const other = render(initial);
    await child(other).setValue("o-1");
    await other.find("[data-testid=visit-send]").trigger("click");
    expect(submitted(other)?.client_uuid).not.toBe(initial.client_uuid);
  });
});
