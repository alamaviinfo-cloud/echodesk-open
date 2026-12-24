<script setup lang="ts">
import { computed, inject, onBeforeUnmount, onMounted, ref } from "vue";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "~/utils/cn";
import { ACTION_LIST_KEY, ACTION_LIST_ROW } from "~/utils/actionList";
import { useCamUi } from "~/composables/useCamUi";
import { PREFER_PRIMARY_KEY, PRIMARY_GROUP_KEY, primaryEntryId } from "~/utils/camPrimary";
import CamSavedMark from "~/components/ui/CamSavedMark.vue";

const buttonVariants = cva(
  "relative inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-[color,background-color,border-color,box-shadow,transform] duration-150 ease-out active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 ring-offset-background disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground shadow-sm hover:bg-primary-700",
        destructive: "bg-destructive text-destructive-foreground shadow-sm hover:bg-red-700",
        outline: "border border-input bg-background text-foreground shadow-sm hover:bg-muted hover:border-slate-300",
        secondary: "bg-secondary text-secondary-foreground hover:bg-surface-hover",
        ghost: "text-foreground hover:bg-muted",
        link: "text-primary underline-offset-4 hover:underline active:scale-100",
      },
      // Finger input (pointer: coarse) gets 44 px targets: default/icon grow, sm keeps its
      // look and extends an invisible hit area instead.
      size: {
        default: "h-10 px-4 [@media(pointer:coarse)]:h-11",
        sm: "h-9 px-3 [@media(pointer:coarse)]:after:absolute [@media(pointer:coarse)]:after:inset-x-0 [@media(pointer:coarse)]:after:-inset-y-1 [@media(pointer:coarse)]:after:content-['']",
        lg: "h-11 px-6 text-base",
        icon: "size-10 [@media(pointer:coarse)]:size-11",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

type ButtonVariants = VariantProps<typeof buttonVariants>;

const props = withDefaults(
  defineProps<{
    variant?: ButtonVariants["variant"];
    size?: ButtonVariants["size"];
    type?: "button" | "submit" | "reset";
    disabled?: boolean;
    loading?: boolean;
    /**
     * Opt-in save confirmation: pass `saved` from `useCamSaved()` (`utils/camMoments.ts`)
     * and the button shows "✓ Kaydedildi" for 1.2 s after a save the server accepted, at a fixed width.
     */
    saved?: boolean;
    class?: string;
  }>(),
  // `saved: undefined` keeps an absent prop undefined (not cast to false): only opted-in buttons get the mark.
  { type: "button", saved: undefined },
);

// Inside an action sheet ("⋯" overflow) the button becomes a full-width list row.
const inActionList = inject(ACTION_LIST_KEY, false);
const LIST_TONES: Partial<Record<NonNullable<ButtonVariants["variant"]>, string>> = { destructive: "text-danger" };

// The look comes from `cam-ui.css` hooks; only the layout stays a utility, so a
// caller's classes still win over the look (the hooks sit in Tailwind's components layer).
const cam = useCamUi();
const CAM_LAYOUT = "relative inline-flex items-center justify-center gap-2 whitespace-nowrap";
const CAM_VARIANT: Record<NonNullable<ButtonVariants["variant"]>, string> = {
  default: "cam-btn--primary", destructive: "cam-btn--danger", outline: "cam-btn--outline",
  secondary: "cam-btn--secondary", ghost: "cam-btn--ghost", link: "cam-btn--link",
};
const CAM_SIZE: Record<NonNullable<ButtonVariants["size"]>, string> = { default: "cam-btn--md", sm: "cam-btn--sm", lg: "cam-btn--lg", icon: "cam-btn--icon" };
const CAM_ROW = "relative flex h-12 w-full items-center justify-start gap-3 [&>svg]:size-5 cam-sheet-row";

// The glass design's single-primary rule (utils/camPrimary.ts): in a page header only one primary button draws as primary.
const el = ref<HTMLButtonElement | null>(null);
const group = inject(PRIMARY_GROUP_KEY, null);
const entryId = primaryEntryId();
const preferred = inject(PREFER_PRIMARY_KEY, null);
let leave: (() => void) | null = null;
onMounted(() => {
  if (group && !inActionList) leave = group.register({ id: entryId, preferred: () => !!preferred?.value, candidate: () => (props.variant ?? "default") === "default", el: () => el.value });
});
onBeforeUnmount(() => leave?.());
const camVariant = computed(() => {
  const variant = props.variant ?? "default";
  return group?.calm.value.has(entryId) ? "cam-btn--outline" : CAM_VARIANT[variant];
});
</script>

<template>
  <button
    ref="el"
    :type="type"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
    :data-saved="saved || undefined"
    :class="inActionList
      ? cam
        ? cn($props.class, CAM_ROW, props.variant === 'destructive' && 'cam-sheet-row--danger')
        : cn(buttonVariants({ variant, size }), $props.class, ACTION_LIST_ROW, '[&>svg]:size-5', LIST_TONES[props.variant ?? 'default'])
      : cam
        ? cn(CAM_LAYOUT, 'cam-btn', camVariant, CAM_SIZE[props.size ?? 'default'], $props.class)
        : cn(buttonVariants({ variant, size }), $props.class)"
  >
    <span v-if="loading" class="inline-block size-4 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden="true" />
    <CamSavedMark v-if="saved !== undefined" :saved="saved"><slot /></CamSavedMark>
    <slot v-else />
  </button>
</template>
