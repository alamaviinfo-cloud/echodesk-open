<script setup lang="ts">
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

defineProps<{
  modelValue?: string | null;
  placeholder?: string;
  disabled?: boolean;
  rows?: number;
  class?: string;
}>();

defineEmits<{ "update:modelValue": [value: string] }>();
const cam = useCamUi();
</script>

<template>
  <textarea
    :value="modelValue ?? ''"
    :placeholder="placeholder"
    :disabled="disabled"
    :rows="rows ?? 3"
    :class="cam ? cn('flex w-full resize-y cam-input cam-input--multiline', $props.class) : cn(
      'flex w-full resize-y rounded-lg border border-input bg-field px-3 py-2 text-base text-foreground shadow-sm transition-colors duration-150 sm:text-sm',
      'placeholder:text-muted-foreground hover:border-slate-300',
      'focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
      'aria-[invalid=true]:border-red-400',
      'disabled:cursor-not-allowed disabled:bg-muted/50 disabled:opacity-60',
      $props.class,
    )"
    @input="$emit('update:modelValue', ($event.target as HTMLTextAreaElement).value)"
  />
</template>
