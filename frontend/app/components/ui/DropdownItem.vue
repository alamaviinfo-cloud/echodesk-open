<script setup lang="ts">
import { computed, inject, type Component } from "vue";
import { cn } from "~/utils/cn";
import { DROPDOWN_KEY } from "~/composables/useDropdown";

const props = withDefaults(
  defineProps<{
    icon?: Component;
    danger?: boolean;
    disabled?: boolean;
    active?: boolean;
    /**
     * Set for a choice (`menuitemradio`, one of several) or a toggle (`checkbox`: `menuitemcheckbox`), so
     * screen readers hear whether it is on; leave unset for a plain action.
     */
    checked?: boolean;
    checkbox?: boolean;
    /** A choice among several that may be on at once: the menu stays open for the next one. */
    keepOpen?: boolean;
  }>(),
  { checked: undefined },
);
const role = computed(() => (props.checked === undefined ? "menuitem" : props.checkbox ? "menuitemcheckbox" : "menuitemradio"));
const emit = defineEmits<{ select: [event: MouseEvent] }>();
const dropdown = inject(DROPDOWN_KEY, null);

function onClick(event: MouseEvent) {
  emit("select", event);
  if (!props.keepOpen) dropdown?.close();
}
</script>

<template>
  <button
    type="button"
    :role="role"
    :aria-checked="checked === undefined ? undefined : checked"
    :disabled="disabled"
    :class="cn(
      'flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors duration-100 focus-visible:outline-none disabled:opacity-50',
      props.danger ? 'text-danger hover:bg-danger-surface focus-visible:bg-danger-surface' : 'text-foreground hover:bg-muted focus-visible:bg-muted',
      props.active && 'bg-primary-50 font-medium text-primary-700',
    )"
    @click="onClick"
  >
    <component :is="icon" v-if="icon" class="size-4 shrink-0 text-current opacity-80" aria-hidden="true" />
    <slot />
  </button>
</template>
