<script setup lang="ts">
import { computed, useId } from "vue";
import { Minus, Plus } from "lucide-vue-next";

/** − n + with big buttons for counts (parcels, kits); the number can also be typed. */
const props = withDefaults(defineProps<{ label: string; min?: number; max?: number }>(), { min: 1, max: 9999 });
const model = defineModel<number>({ required: true });
const { t } = useI18n();
const inputId = useId();

const canDecrease = computed(() => model.value > props.min);
const canIncrease = computed(() => model.value < props.max);

function clamp(value: number): number {
  if (!Number.isFinite(value)) return props.min;
  return Math.min(props.max, Math.max(props.min, Math.round(value)));
}
function step(delta: number) {
  model.value = clamp(model.value + delta);
}
function onInput(event: Event) {
  const raw = (event.target as HTMLInputElement).value;
  if (raw !== "") model.value = clamp(Number(raw));
}
function onBlur(event: Event) {
  (event.target as HTMLInputElement).value = String(model.value);
}
</script>

<template>
  <div>
    <label :for="inputId" class="mb-1.5 block text-sm font-medium">{{ label }}</label>
    <div class="flex items-stretch gap-2">
      <button
        type="button"
        class="grid size-14 shrink-0 place-items-center rounded-xl border border-border bg-card text-foreground transition-transform duration-150 active:scale-95 disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        :disabled="!canDecrease"
        :aria-label="t('quick.decrease')"
        data-testid="stepper-minus"
        @click="step(-1)"
      >
        <Minus class="size-6" aria-hidden="true" />
      </button>
      <input
        :id="inputId"
        :value="model"
        type="text"
        inputmode="numeric"
        pattern="[0-9]*"
        enterkeyhint="done"
        class="h-14 w-full min-w-0 rounded-xl border border-input bg-background text-center text-2xl font-semibold tabular-nums focus-visible:border-primary-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-200"
        data-testid="stepper-input"
        @input="onInput"
        @blur="onBlur"
      >
      <button
        type="button"
        class="grid size-14 shrink-0 place-items-center rounded-xl border border-border bg-card text-foreground transition-transform duration-150 active:scale-95 disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        :disabled="!canIncrease"
        :aria-label="t('quick.increase')"
        data-testid="stepper-plus"
        @click="step(1)"
      >
        <Plus class="size-6" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
