<script setup lang="ts">
import { AlertCircle, Check } from "lucide-vue-next";

const props = defineProps<{
  steps: string[];
  current: number;
  /** Indexes of steps that failed validation. */
  invalid?: number[];
}>();

const emit = defineEmits<{ select: [index: number] }>();

const { t } = useI18n();
const heading = ref<HTMLElement | null>(null);

const progress = computed(() => `${((props.current + 1) / props.steps.length) * 100}%`);

/** Moves focus to the step title so keyboard and screen-reader users land on the new step. */
function focusHeading() {
  heading.value?.focus();
}

defineExpose({ focusHeading });
</script>

<template>
  <nav class="space-y-2.5 border-b border-slate-100 pb-3" :aria-label="t('volunteers.stepsLabel')">
    <div class="flex items-center justify-between gap-2">
      <h3 ref="heading" tabindex="-1" class="text-sm font-semibold text-slate-700 focus:outline-none" data-testid="step-title">
        {{ steps[current] }}
      </h3>
      <span class="whitespace-nowrap text-xs text-muted-foreground" data-testid="step-counter">
        {{ t("volunteers.stepCounter", { current: current + 1, total: steps.length }) }}
      </span>
    </div>
    <div class="h-1.5 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
      <div class="h-full rounded-full bg-primary-500 transition-[width] duration-200" :style="{ width: progress }" />
    </div>
    <ol class="flex flex-wrap gap-1">
      <li v-for="(label, idx) in steps" :key="label">
        <button
          type="button"
          class="flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors"
          :class="
            invalid?.includes(idx)
              ? 'bg-red-50 text-red-700 ring-1 ring-inset ring-red-200'
              : current === idx
                ? 'bg-primary-600 text-white'
                : idx < current
                  ? 'bg-primary-50 text-primary-700 hover:bg-primary-100'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
          "
          :aria-current="current === idx ? 'step' : undefined"
          @click="emit('select', idx)"
        >
          <AlertCircle v-if="invalid?.includes(idx)" class="size-3" aria-hidden="true" />
          <Check v-else-if="idx < current" class="size-3" aria-hidden="true" />
          <span v-else class="font-bold" aria-hidden="true">{{ idx + 1 }}</span>
          {{ label }}
          <span v-if="invalid?.includes(idx)" class="sr-only">({{ t("volunteers.stepHasErrors") }})</span>
        </button>
      </li>
    </ol>
  </nav>
</template>
