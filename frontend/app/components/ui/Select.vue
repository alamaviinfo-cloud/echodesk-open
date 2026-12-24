<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { cn } from "~/utils/cn";

export interface SelectOption {
  value: string | number;
  label: string;
  disabled?: boolean;
}

const props = withDefaults(
  defineProps<{
    modelValue?: string | number | null;
    options?: SelectOption[];
    /** Adds an empty first option (value ""). */
    placeholder?: string;
    size?: "sm" | "md";
    disabled?: boolean;
    class?: string;
  }>(),
  { size: "md" },
);

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

// aria-label, id, name, required… belong on the <select>, not the wrapper div.
defineOptions({ inheritAttrs: false });
</script>

<template>
  <div :class="cn('relative w-full', $props.class)">
    <select
      v-bind="$attrs"
      :value="modelValue ?? ''"
      :disabled="disabled"
      :class="cn('ui-select appearance-none bg-none', props.size === 'sm' && 'ui-select-sm')"
      @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
    >
      <option v-if="placeholder !== undefined" value="">{{ placeholder }}</option>
      <option v-for="opt in options" :key="opt.value" :value="opt.value" :disabled="opt.disabled">{{ opt.label }}</option>
      <slot />
    </select>
    <ChevronDown class="pointer-events-none absolute end-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
  </div>
</template>
