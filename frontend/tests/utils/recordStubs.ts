import { defineComponent, h } from "vue";

/** Light doubles of the form controls the record template opens in place. */
const field = (tag: "input" | "textarea") => defineComponent({
  props: ["modelValue", "type"],
  emits: ["update:modelValue"],
  render() {
    return h(tag, {
      ...this.$attrs,
      type: tag === "input" ? this.type ?? "text" : undefined,
      value: this.modelValue ?? "",
      onInput: (e: Event) => this.$emit("update:modelValue", (e.target as HTMLInputElement).value),
    });
  },
});

export const recordStubs = {
  UiInput: field("input"),
  UiTextarea: field("textarea"),
  UiSelect: defineComponent({
    props: ["modelValue", "options"],
    emits: ["update:modelValue"],
    render() {
      return h("select", {
        ...this.$attrs,
        value: this.modelValue ?? "",
        onChange: (e: Event) => this.$emit("update:modelValue", (e.target as HTMLSelectElement).value),
      }, (this.options ?? []).map((o: { value: string; label: string }) => h("option", { value: o.value }, o.label)));
    },
  }),
  UiButton: defineComponent({
    props: ["type", "loading", "disabled", "variant", "size"],
    emits: ["click"],
    render() {
      return h("button", { ...this.$attrs, type: this.type ?? "button", disabled: this.disabled || this.loading, onClick: () => this.$emit("click") }, this.$slots.default?.());
    },
  }),
  UiSkeleton: true,
  UiHiddenValue: defineComponent({ render: () => h("span", { "data-testid": "hidden-value" }, "•••") }),
};
