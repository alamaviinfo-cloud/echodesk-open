<script setup lang="ts">
import { useCamUi } from "~/composables/useCamUi";

/**
 * The on/off switch (`role="switch"`): a transparent checkbox laid over its track, so a click or tap on the
 * track hits the checkbox itself and toggles it — inside a `<label>` or not (a switch outside
 * a label could only be turned on by keyboard). Inside a `<label>` the whole row toggles too, and a click on
 * the track still toggles once: the browser skips label activation when the control itself is clicked.
 * Name it with `labelledby` (the title's id) — never the whole label, which would read the hint twice — with
 * the hint as `describedby`. The parent decides what `checked` is.
 */
const props = defineProps<{
  checked: boolean;
  disabled?: boolean;
  busy?: boolean;
  /** Id of the element that names the switch. */
  labelledby?: string;
  /** Id of the hint below it. */
  describedby?: string;
  /** Only where no visible title exists. */
  label?: string;
  testid?: string;
}>();
const emit = defineEmits<{ change: [event: Event] }>();
// Track and thumb from `cam-ui.css`.
const cam = useCamUi();
</script>

<template>
  <span class="relative mt-0.5 inline-flex shrink-0 items-center">
    <input
      type="checkbox"
      role="switch"
      class="peer absolute inset-0 z-10 m-0 size-full cursor-pointer appearance-none opacity-0 disabled:cursor-not-allowed"
      :checked="props.checked"
      :disabled="disabled"
      :aria-busy="busy || undefined"
      :aria-labelledby="labelledby"
      :aria-describedby="describedby"
      :aria-label="label"
      :data-testid="testid"
      @change="emit('change', $event)"
    />
    <span
      :class="cam ? 'cam-switch-track' : 'h-6 w-11 rounded-full bg-control-track transition-colors duration-150 peer-checked:bg-primary-600 peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-2 peer-disabled:opacity-50'"
      aria-hidden="true"
    />
    <span
      :class="cam ? 'cam-switch-thumb' : 'pointer-events-none absolute start-0.5 top-0.5 size-5 rounded-full bg-on-solid shadow transition-transform duration-150 peer-checked:translate-x-5 rtl:peer-checked:-translate-x-5'"
      aria-hidden="true"
    />
  </span>
</template>
