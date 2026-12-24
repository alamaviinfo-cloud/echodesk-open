<script setup lang="ts">
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

defineProps<{
  modelValue?: string | number | null;
  type?: string;
  placeholder?: string;
  disabled?: boolean;
  class?: string;
}>();

defineEmits<{ "update:modelValue": [value: string] }>();
// The field's look from `cam-ui.css`; a caller's classes still win.
const cam = useCamUi();
</script>

<template>
  <input
    :value="modelValue ?? ''"
    :type="type ?? 'text'"
    :placeholder="placeholder"
    :disabled="disabled"
    :class="cam ? cn('flex w-full cam-input', $props.class) : cn(
      // 16px on phones so iOS doesn't zoom the page on focus.
      'flex h-10 w-full rounded-lg border border-input bg-field px-3 text-base text-foreground shadow-sm transition-colors duration-150 sm:text-sm',
      'placeholder:text-muted-foreground hover:border-slate-300',
      'focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
      'aria-[invalid=true]:border-red-400 aria-[invalid=true]:focus-visible:ring-red-200',
      'disabled:cursor-not-allowed disabled:bg-muted/50 disabled:opacity-60',
      $props.class,
    )"
    @input="$emit('update:modelValue', ($event.target as HTMLInputElement).value)"
  />
</template>
