import { beforeEach, describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import AssessmentFieldInput from "~/components/assessments/AssessmentFieldInput.vue";
import UiNumberInput from "~/components/ui/NumberInput.vue";
import { CHOICES, SECTIONS, type FieldDef } from "~/utils/assessments/choices";
import type { FormValue } from "~/utils/assessments/form";
import { detailComponents, detailStubs, stubDetailNuxt } from "../utils/orphanDetailFixtures";
import { choiceNames, declaredName } from "../utils/declaredName";

// The assessment form's chips and yes/no answers name themselves with their visible words,
// never their code ("rent", "yes") or the browser's "on".

const FIELDS = SECTIONS.flatMap((section) => section.fields);
const fieldOf = (kind: FieldDef["kind"]) => FIELDS.find((field) => field.kind === kind)!;
const render = (def: FieldDef, modelValue: FormValue) =>
  mount(AssessmentFieldInput, { props: { def, modelValue }, global: { stubs: { ...detailStubs, UiNumberInput: true }, components: detailComponents } });

describe("AssessmentFieldInput accessible names", () => {
  beforeEach(() => {
    stubDetailNuxt(["assessments.collect"]);
  });

  it("names the yes / no radios by their words", () => {
    const wrapper = render(fieldOf("bool"), "");
    expect(choiceNames(wrapper.element)).toEqual(["assessments.yes", "assessments.no"]);
  });

  for (const kind of ["single", "multi"] as const) {
    it(`names each ${kind} choice chip by its words, never its code`, () => {
      const def = fieldOf(kind);
      const wrapper = render(def, kind === "multi" ? [] : "");
      const keys = CHOICES[def.choices!];
      expect(choiceNames(wrapper.element)).toEqual(keys.map((key) => `assessments.choices.${def.choices}.${key}`));
      for (const input of wrapper.findAll("input")) {
        const element = input.element as HTMLInputElement;
        expect(declaredName(element)).toBe(element.closest("label")!.textContent!.trim());
      }
    });
  }

  it("writes a year without a thousands separator and other numbers with one", () => {
    const shown = (def: FieldDef, value: string) => {
      const wrapper = mount(AssessmentFieldInput, { props: { def, modelValue: value }, global: { stubs: detailStubs, components: { ...detailComponents, UiNumberInput } } });
      return (wrapper.get("input[inputmode=decimal]").element as HTMLInputElement).value;
    };
    expect(shown(FIELDS.find((field) => field.key === "head_birth_year")!, "1986")).toBe("1986");
    expect(shown(FIELDS.find((field) => field.key === "monthly_rent")!, "1986")).toMatch(/^1[.,]986[.,]00$/);
  });
});
