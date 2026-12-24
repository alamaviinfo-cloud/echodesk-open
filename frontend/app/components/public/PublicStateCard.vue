<script setup lang="ts">
import type { LucideIcon } from "lucide-vue-next";
import { useCamUi } from "~/composables/useCamUi";
import type { StatusFamily } from "~/utils/status";
import { STATUS_CAM_CLASS } from "~/utils/statusRing";

// A full-width message for public pages: not found, closed, cancelled, ended…
const props = withDefaults(
  defineProps<{
    icon: LucideIcon;
    title: string;
    hint?: string;
    tone?: "neutral" | "warning" | "danger";
    /** The glass design's ring for this state; by default the tone's (neutral = over, warning = waiting, danger = problem). */
    family?: StatusFamily;
  }>(),
  { tone: "neutral", hint: undefined, family: undefined },
);

const TONES = {
  neutral: "bg-slate-100 text-slate-600",
  warning: "bg-amber-100 text-amber-700",
  danger: "bg-rose-100 text-rose-700",
} as const;
const FAMILIES = { neutral: "closed", warning: "waiting", danger: "problem" } as const;

// Classes only; the state's ring and words start-aligned on the sheet.
const cam = useCamUi();
const ring = computed<StatusFamily>(() => props.family ?? FAMILIES[props.tone]);
</script>

<template>
  <UiCard :class="cam ? 'cam-public-state p-v2-24' : 'px-6 py-10 text-center'" data-testid="public-state">
    <UiStatusRing v-if="cam" :family="ring" :class="['cam-public-ring', STATUS_CAM_CLASS[ring]]" />
    <div v-else :class="['mx-auto mb-4 grid size-14 place-items-center rounded-full', TONES[props.tone]]" aria-hidden="true">
      <component :is="icon" class="size-7" />
    </div>
    <h2 :class="cam ? 'cam-public-title' : 'text-lg font-semibold text-foreground'">{{ title }}</h2>
    <p v-if="hint" :class="cam ? 'cam-public-lede' : 'mx-auto mt-1 max-w-sm text-base text-slate-600 sm:text-sm'">{{ hint }}</p>
    <div v-if="$slots.default" :class="cam ? 'mt-v2-12 flex flex-wrap gap-2' : 'mt-5 flex flex-wrap justify-center gap-2'">
      <slot />
    </div>
  </UiCard>
</template>
