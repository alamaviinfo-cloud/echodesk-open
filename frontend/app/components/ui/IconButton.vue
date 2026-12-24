<script setup lang="ts">
import { inject } from "vue";
import { cn } from "~/utils/cn";
import { ACTION_LIST_KEY, ACTION_LIST_ROW } from "~/utils/actionList";
import { useCamUi } from "~/composables/useCamUi";

const props = withDefaults(
  defineProps<{
    /** Required: read by screen readers and shown as a tooltip. */
    label: string;
    variant?: "ghost" | "outline" | "danger";
    /** sm is visually 32px but keeps a 40px touch target (44px on touch screens). */
    size?: "sm" | "md";
    type?: "button" | "submit";
    disabled?: boolean;
    pressed?: boolean;
    class?: string;
  }>(),
  // `pressed: undefined` stops Vue's boolean casting, so plain buttons don't announce as toggles.
  { variant: "ghost", size: "md", type: "button", pressed: undefined },
);

const VARIANTS = {
  ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
  outline: "border border-input bg-background text-muted-foreground shadow-sm hover:bg-muted hover:text-foreground",
  danger: "text-muted-foreground hover:bg-danger-surface hover:text-danger",
} as const;

const SIZES = {
  sm: "size-8 after:absolute after:-inset-1 after:content-[''] [@media(pointer:coarse)]:after:-inset-1.5",
  md: "size-10 [@media(pointer:coarse)]:size-11",
} as const;

// Look from `cam-ui.css` hooks.
const cam = useCamUi();
const CAM_VARIANTS = { ghost: "cam-iconbtn--ghost", outline: "cam-iconbtn--outline", danger: "cam-iconbtn--danger" } as const;
const CAM_SIZES = { sm: "cam-iconbtn--sm", md: "cam-iconbtn--md" } as const;

// Inside an action sheet ("⋯" overflow) the icon button becomes a list row that shows its label.
const inActionList = inject(ACTION_LIST_KEY, false);
</script>

<template>
  <button
    :type="type"
    :disabled="disabled"
    :aria-label="inActionList ? undefined : label"
    :title="inActionList ? undefined : label"
    :aria-pressed="pressed === undefined ? undefined : pressed"
    :class="inActionList
      ? cam
        ? cn('relative flex h-12 w-full items-center justify-start gap-3 [&>svg]:size-5 cam-sheet-row', props.variant === 'danger' && 'cam-sheet-row--danger')
        : cn(ACTION_LIST_ROW, '[&>svg]:size-5 disabled:pointer-events-none disabled:opacity-40', props.variant === 'danger' && 'text-danger hover:bg-danger-surface')
      : cam
        ? cn('relative inline-grid shrink-0 place-items-center cam-iconbtn', CAM_SIZES[props.size], CAM_VARIANTS[props.variant], $props.class)
        : cn(
        'relative inline-grid shrink-0 place-items-center rounded-lg transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-40',
        SIZES[props.size],
        VARIANTS[props.variant],
        $props.class,
      )"
  >
    <slot />
    <span v-if="inActionList">{{ label }}</span>
  </button>
</template>
