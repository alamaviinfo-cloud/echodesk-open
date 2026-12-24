<script setup lang="ts">
import type { LucideIcon } from "lucide-vue-next";

export interface QuickChoiceOption {
  value: string;
  label: string;
  hint?: string;
  icon?: LucideIcon;
}

/** Big single-choice buttons (a radio group) — easier than a select with one thumb. */
defineProps<{
  options: QuickChoiceOption[];
  label: string;
  /** Stack the options (with hints) instead of a row of equal buttons. */
  stacked?: boolean;
}>();
const model = defineModel<string>({ required: true });
</script>

<template>
  <div role="radiogroup" :aria-label="label" :class="stacked ? 'space-y-2' : 'flex gap-2'">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      role="radio"
      :aria-checked="model === option.value"
      class="flex min-h-12 items-center gap-3 rounded-xl border px-4 py-2.5 text-left text-base font-medium transition-[transform,background-color,border-color] duration-150 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :class="[
        stacked ? 'w-full' : 'flex-1 justify-center text-center',
        model === option.value ? 'border-primary-500 bg-primary-50 text-primary-800 ring-1 ring-primary-500' : 'border-border bg-card text-slate-700',
      ]"
      :data-testid="`choice-${option.value}`"
      @click="model = option.value"
    >
      <component :is="option.icon" v-if="option.icon" class="size-5 shrink-0" :class="model === option.value ? 'text-primary-600' : 'text-slate-500'" aria-hidden="true" />
      <span class="min-w-0">
        <span class="block">{{ option.label }}</span>
        <span v-if="option.hint" class="block text-sm font-normal text-slate-600">{{ option.hint }}</span>
      </span>
    </button>
  </div>
</template>
