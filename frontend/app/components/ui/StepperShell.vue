<script setup lang="ts">
import { computed, nextTick, ref, toRef, watch } from "vue";
import { ArrowLeft, ArrowRight, Check } from "lucide-vue-next";
import type { StepperStep } from "~/components/ui/Stepper.vue";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { useRouteStep } from "~/composables/useRouteStep";
import { mediaBelow } from "~/utils/breakpoints";

/**
 * The one multi-step shell: the `UiStepper` rail (on phones only "title · n / m" and the
 * bar), the current step's panel, and a footer with Back, "Save and exit" and Next / the finish action. The step
 * lives in the URL query (`useRouteStep`). The page owns the data and saving; the shell only moves between steps.
 */
const props = withDefaults(
  defineProps<{
    steps: readonly StepperStep[];
    /** Accessible name of the step list. */
    label?: string;
    /** Query parameter holding the step key. */
    param?: string;
    /** Only steps up to the furthest reached may be picked on the rail (a link or refresh still opens its step). */
    linear?: boolean;
    /** Furthest step the record already reached (e.g. a saved draft). */
    reached?: number;
    /** Checks a step before moving past it (each skipped one too); false stops on that step. */
    validate?: (key: string) => boolean | Promise<boolean>;
    /** Text of the last step's primary action. */
    finishLabel?: string;
    /** Offer "Save and exit" (emits `save-exit`). */
    saveExit?: boolean;
    /** A save or the finish is running: the actions wait. */
    busy?: boolean;
  }>(),
  { label: "", param: "step", linear: true, reached: undefined, validate: undefined, finishLabel: "", saveExit: false, busy: false },
);

const emit = defineEmits<{ "update:step": [key: string]; finish: []; "save-exit": [key: string] }>();

const { t } = useI18n();
const phone = useMediaQuery(mediaBelow("md"));
const rail = ref<{ focusHeading: () => void } | null>(null);
const checking = ref(false);
const keys = computed<readonly string[]>(() => props.steps.map((step) => step.key));
const step = useRouteStep(keys, { param: props.param, reached: toRef(props, "reached") });
const railSteps = computed<StepperStep[]>(() => props.steps.map((s) => ({ ...s })));
const waiting = computed(() => props.busy || checking.value);

async function passes(key: string): Promise<boolean> {
  if (!props.validate) return true;
  checking.value = true;
  try {
    return await props.validate(key);
  } finally {
    checking.value = false;
  }
}

/** Forward moves check every step they pass; the first that fails is where the person lands. */
async function moveTo(index: number) {
  const from = step.current.value;
  if (index === from || index < 0 || index >= props.steps.length) return;
  let target = index;
  for (let i = from; i < index; i++) {
    if (!(await passes(props.steps[i]!.key))) {
      target = i;
      break;
    }
  }
  if (target === from) return;
  step.go(target);
  emit("update:step", props.steps[target]!.key);
}

// The URL changes asynchronously (router.replace): focus the title once the new step shows, back button included.
watch(() => step.current.value, () => void nextTick(() => rail.value?.focusHeading()));

async function next() {
  if (!step.isLast.value) return moveTo(step.current.value + 1);
  if (await passes(step.key.value)) emit("finish");
}
</script>

<template>
  <div class="space-y-v2-24" data-testid="ui-stepper-shell">
    <UiStepper
      ref="rail"
      :steps="railSteps"
      :current="step.current.value"
      :reached="step.reached.value"
      :linear="linear"
      :compact="phone"
      :label="label || t('ui.stepper.label')"
      @select="moveTo"
    />
    <div class="min-w-0" data-testid="ui-stepper-panel">
      <slot :name="`step-${step.key.value}`" :step="step.key.value" :index="step.current.value">
        <slot :step="step.key.value" :index="step.current.value" />
      </slot>
    </div>
    <div class="flex flex-wrap items-center justify-between gap-v2-8 border-t border-v2-border pt-v2-16" data-testid="ui-stepper-footer">
      <UiButton v-if="!step.isFirst.value" variant="ghost" :disabled="waiting" data-testid="ui-stepper-back" @click="moveTo(step.current.value - 1)">
        <ArrowLeft class="size-4 rtl:-scale-x-100" aria-hidden="true" /> {{ t("common.back") }}
      </UiButton>
      <span v-else />
      <div class="flex flex-wrap items-center gap-v2-8">
        <UiButton v-if="saveExit" variant="outline" :disabled="waiting" data-testid="ui-stepper-save-exit" @click="emit('save-exit', step.key.value)">
          {{ t("ui.stepper.saveExit") }}
        </UiButton>
        <UiButton :loading="waiting" data-testid="ui-stepper-next" @click="next">
          <template v-if="step.isLast.value"><Check class="size-4" aria-hidden="true" /> {{ finishLabel || t("ui.stepper.finish") }}</template>
          <template v-else>{{ t("common.next") }} <ArrowRight class="size-4 rtl:-scale-x-100" aria-hidden="true" /></template>
        </UiButton>
      </div>
    </div>
  </div>
</template>
