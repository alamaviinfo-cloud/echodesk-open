<script setup lang="ts">
import { AlertCircle, Check, Minus } from "lucide-vue-next";

/**
 * Progress for multi-step flows: the current step's title (focus target), "n / total", a
 * progress bar and the step chips. Steps can be marked done, skipped or invalid; chips are
 * buttons unless `linear` (then only already visited steps can be picked).
 * Generalized from `VolunteerWizardStepper`.
 */
export interface StepperStep {
  key: string;
  label: string;
  state?: "done" | "skipped" | "invalid";
  optional?: boolean;
}

const props = withDefaults(
  defineProps<{
    steps: StepperStep[];
    current: number;
    /** Accessible name of the step list. */
    label?: string;
    /** Only steps up to the furthest reached may be picked. */
    linear?: boolean;
    reached?: number;
    /** Hide the chip row (phones show title + bar only). */
    compact?: boolean;
  }>(),
  { label: "", linear: false, reached: undefined, compact: false },
);

const emit = defineEmits<{ select: [index: number] }>();

const { t } = useI18n();
const heading = ref<HTMLElement | null>(null);

const progress = computed(() => `${((props.current + 1) / Math.max(props.steps.length, 1)) * 100}%`);
const furthest = computed(() => props.reached ?? props.current);

function selectable(index: number): boolean {
  return !props.linear || index <= furthest.value;
}

function chipClass(step: StepperStep, index: number): string {
  if (step.state === "invalid") return "bg-danger-surface text-danger ring-1 ring-inset ring-danger-border";
  if (index === props.current) return "bg-primary-600 text-white";
  if (step.state === "done") return "bg-primary-50 text-primary-700 hover:bg-primary-100";
  if (step.state === "skipped") return "bg-surface-muted text-muted-foreground hover:bg-surface-hover";
  return "bg-surface-muted text-muted-foreground hover:bg-surface-hover";
}

/** Moves focus to the step title so keyboard and screen-reader users land on the new step. */
function focusHeading() {
  heading.value?.focus();
}

defineExpose({ focusHeading });
</script>

<template>
  <nav class="space-y-2.5" :aria-label="label || t('setup.stepper.label')" data-testid="ui-stepper">
    <div class="flex items-center justify-between gap-2">
      <p ref="heading" tabindex="-1" class="text-sm font-semibold text-foreground focus:outline-none" data-testid="step-title">
        {{ steps[current]?.label }}
      </p>
      <span class="whitespace-nowrap text-xs text-muted-foreground" data-testid="step-counter">
        {{ t("setup.stepper.counter", { current: current + 1, total: steps.length }) }}
      </span>
    </div>
    <div class="h-1.5 overflow-hidden rounded-full bg-surface-muted" aria-hidden="true">
      <div class="h-full rounded-full bg-primary-500 transition-[width] duration-200" :style="{ width: progress }" />
    </div>
    <ol v-if="!compact" class="flex flex-wrap gap-1">
      <li v-for="(step, idx) in steps" :key="step.key">
        <button
          type="button"
          class="flex min-h-7 items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60 [@media(pointer:coarse)]:min-h-11"
          :class="chipClass(step, idx)"
          :aria-current="current === idx ? 'step' : undefined"
          :disabled="!selectable(idx)"
          :data-testid="`step-chip-${step.key}`"
          @click="emit('select', idx)"
        >
          <AlertCircle v-if="step.state === 'invalid'" class="size-3" aria-hidden="true" />
          <Check v-else-if="step.state === 'done' && idx !== current" class="size-3" aria-hidden="true" />
          <Minus v-else-if="step.state === 'skipped' && idx !== current" class="size-3" aria-hidden="true" />
          <span v-else class="font-bold" aria-hidden="true">{{ idx + 1 }}</span>
          {{ step.label }}
          <span v-if="step.state" class="sr-only">({{ t(`setup.stepper.state.${step.state}`) }})</span>
        </button>
      </li>
    </ol>
  </nav>
</template>
