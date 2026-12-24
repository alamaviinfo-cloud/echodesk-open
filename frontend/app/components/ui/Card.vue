<script setup lang="ts">
import type { ClassValue } from "clsx";
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";
defineProps<{
  class?: ClassValue;
  /** Clickable card: lifts slightly on hover. Only use when the whole card acts. */
  interactive?: boolean;
}>();
// A flat opaque sheet card (hairline, no shadow, no lift) from `cam-ui.css`.
const cam = useCamUi();
</script>

<template>
  <div :class="cam ? cn('cam-card', interactive && 'cam-card--interactive', $props.class) : cn(
    'rounded-2xl border border-border bg-card text-card-foreground shadow-sm',
    interactive && 'cursor-pointer transition-[transform,box-shadow,border-color] duration-150 ease-out hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md active:translate-y-0',
    $props.class
  )">
    <slot />
  </div>
</template>
