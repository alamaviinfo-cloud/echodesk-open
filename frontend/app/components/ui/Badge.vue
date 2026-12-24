<script setup lang="ts">
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset",
  {
    variants: {
      variant: {
        default: "bg-surface-muted text-foreground ring-border",
        primary: "bg-primary-50 text-primary-700 ring-primary-200",
        info: "bg-info-surface text-info ring-info-border",
        success: "bg-success-surface text-success ring-success-border",
        warning: "bg-warning-surface text-warning ring-warning-border",
        danger: "bg-danger-surface text-danger ring-danger-border",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

type BadgeVariants = VariantProps<typeof badgeVariants>;

const props = defineProps<{
  variant?: BadgeVariants["variant"];
  class?: string;
}>();

// The pill from `cam-ui.css`; the tones are the glass states.
const cam = useCamUi();
const CAM_VARIANT: Record<NonNullable<BadgeVariants["variant"]>, string> = {
  default: "cam-badge--neutral", primary: "cam-badge--brand", info: "cam-badge--active",
  success: "cam-badge--done", warning: "cam-badge--waiting", danger: "cam-badge--problem",
};
</script>

<template>
  <span :class="cam ? cn('inline-flex items-center gap-1 cam-badge', CAM_VARIANT[props.variant ?? 'default'], $props.class) : cn(badgeVariants({ variant }), $props.class)">
    <slot />
  </span>
</template>
