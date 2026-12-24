<script setup lang="ts">
import { computed, useId } from "vue";
import { Check } from "lucide-vue-next";

// The round "done" checkbox used on every task row and card.
const props = withDefaults(
  defineProps<{
    completed: boolean;
    /** Task title — part of the accessible name. */
    title: string;
    /** Play the pop animation (only for the task that was just completed). */
    pop?: boolean;
    /** lg: the finger-sized box of My tasks / Today (44 px+ hit area). */
    size?: "sm" | "md" | "lg";
    disabled?: boolean;
    /** Why it's disabled: shown as the tooltip and announced to screen readers. */
    disabledReason?: string;
  }>(),
  { pop: false, size: "md", disabled: false, disabledReason: "" },
);

const emit = defineEmits<{ toggle: [event: MouseEvent] }>();
const { t } = useI18n();
const reasonId = useId();

// aria-disabled (not `disabled`) keeps the button focusable and its tooltip visible,
// so people can find out why they can't tick the task off.
const reason = computed(() => (props.disabled ? props.disabledReason : ""));
const tooltip = computed(() => reason.value || (props.completed ? t("tasks.markIncomplete") : t("tasks.markComplete")));

// The ::after box is the hit area: 18 px + 2×8 on rows, 24–28 px + 2×10 (≥ 44 px) when large.
const BOX = {
  sm: "size-4 border after:-inset-2",
  md: "size-[18px] border after:-inset-2",
  lg: "size-6 border-2 after:-inset-2.5 [@media(pointer:coarse)]:size-7",
} as const;
const CHECK = { sm: "size-2.5", md: "size-3", lg: "size-3.5 [@media(pointer:coarse)]:size-4" } as const;

function onClick(event: MouseEvent) {
  if (props.disabled) return;
  emit("toggle", event);
}
</script>

<template>
  <button
    type="button"
    data-testid="complete-toggle"
    :aria-pressed="props.completed"
    :aria-label="t('tasks.markDoneNamed', { title: props.title })"
    :aria-disabled="props.disabled || undefined"
    :aria-describedby="reason ? reasonId : undefined"
    :title="tooltip"
    class="relative z-10 grid shrink-0 place-items-center rounded-full transition-[color,background-color,border-color,transform] duration-150 after:absolute after:content-[''] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    :class="[
      BOX[props.size],
      props.completed ? 'border-emerald-500 bg-emerald-500 text-white' : 'border-slate-400 text-transparent',
      props.disabled ? 'cursor-not-allowed opacity-50' : 'active:scale-90',
      !props.disabled && !props.completed ? 'hover:border-emerald-500 hover:text-emerald-500' : '',
      props.pop ? 'check-pop' : '',
    ]"
    @click.stop="onClick"
  >
    <Check :class="CHECK[props.size]" :stroke-width="props.size === 'lg' ? 3 : 2" aria-hidden="true" />
    <span v-if="reason" :id="reasonId" class="sr-only">{{ reason }}</span>
  </button>
</template>

<style scoped>
.check-pop {
  animation: check-pop 320ms cubic-bezier(0.2, 1.4, 0.4, 1);
}
@keyframes check-pop {
  0% { transform: scale(0.6); }
  50% { transform: scale(1.25); }
  100% { transform: scale(1); }
}
@media (prefers-reduced-motion: reduce) {
  .check-pop { animation: none; }
}
</style>
