<script setup lang="ts">
import { inject, onMounted, onUpdated, ref, useId } from "vue";
import { FORM_SHELL_SECTION, useFormShellPart } from "~/composables/useFormShell";
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

const props = defineProps<{
  label?: string;
  error?: string;
  required?: boolean;
  hint?: string;
  /** Keep the label for screen readers but hide it visually (dense rows, tables). */
  hideLabel?: boolean;
  class?: string;
}>();

const { t } = useI18n();
const cam = useCamUi();
const root = ref<HTMLElement | null>(null);
const baseId = useId();
const labelId = `${baseId}-label`;
const hintId = `${baseId}-hint`;
const errorId = `${baseId}-error`;
const controlId = ref<string | undefined>();

// Inside a FormPage: a field of its section, counted in the form's index and its "N fields to fix".
const section = inject(FORM_SHELL_SECTION, null);
useFormShellPart((shell) => shell.addField({ section, el: () => root.value, error: () => props.error, required: () => !!props.required }));

const CONTROLS = "input:not([type='hidden']), select, textarea";

/**
 * Wire the label, hint and error to whatever control the slot renders (UiInput,
 * UiNumberInput, a raw <select>…) so screen readers announce them and clicking
 * the label focuses the field. A set of checkboxes/radios becomes a labelled group.
 */
function link() {
  const el = root.value;
  if (!el) return;
  const controls = Array.from(el.querySelectorAll<HTMLInputElement>(CONTROLS));
  const describedBy = props.error ? errorId : props.hint ? hintId : undefined;
  const choiceGroup = controls.length > 1 && controls.every((c) => c.type === "checkbox" || c.type === "radio");

  if (controls.length === 0 || choiceGroup) {
    if (choiceGroup && props.label) {
      el.setAttribute("role", "group");
      el.setAttribute("aria-labelledby", labelId);
    }
    if (controlId.value !== undefined) controlId.value = undefined;
    return;
  }
  const control = controls[0]!;
  if (!control.id) control.id = `${baseId}-control`;
  if (describedBy) control.setAttribute("aria-describedby", describedBy);
  else control.removeAttribute("aria-describedby");
  if (props.error) control.setAttribute("aria-invalid", "true");
  else control.removeAttribute("aria-invalid");
  if (props.required) control.setAttribute("aria-required", "true");
  if (controlId.value !== control.id) controlId.value = control.id;
}

onMounted(link);
onUpdated(link);
</script>

<template>
  <div ref="root" :class="cn('space-y-1.5', $props.class)">
    <UiLabel v-if="label" :id="labelId" :for="controlId" :class="hideLabel ? 'sr-only' : undefined">
      {{ label }}<span v-if="required" class="ml-0.5 text-destructive" aria-hidden="true">*</span>
      <span v-if="required" class="sr-only">({{ t("common.required") }})</span>
    </UiLabel>
    <slot />
    <p v-if="hint && !error" :id="hintId" :class="cam ? 'cam-field-hint' : 'text-xs text-muted-foreground'">{{ hint }}</p>
    <p v-if="error" :id="errorId" :class="cam ? 'cam-field-error' : 'text-xs font-medium text-destructive'" aria-live="polite">{{ error }}</p>
  </div>
</template>
