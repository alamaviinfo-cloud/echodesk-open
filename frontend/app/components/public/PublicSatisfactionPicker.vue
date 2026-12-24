<script setup lang="ts">
// Five large toggle buttons instead of a 1–5 select: readable labels, thumb-sized
// targets, and a second tap clears the (optional) answer.
const props = defineProps<{
  modelValue: number | null;
  label: string;
}>();

const emit = defineEmits<{ "update:modelValue": [value: number | null] }>();
const { t } = useI18n();

const LEVELS = [1, 2, 3, 4, 5] as const;

const ACTIVE = [
  "",
  "border-rose-400 bg-rose-50 text-rose-800",
  "border-orange-400 bg-orange-50 text-orange-800",
  "border-amber-400 bg-amber-50 text-amber-800",
  "border-lime-500 bg-lime-50 text-lime-800",
  "border-emerald-500 bg-emerald-50 text-emerald-800",
];

function toggle(level: number) {
  emit("update:modelValue", props.modelValue === level ? null : level);
}
</script>

<template>
  <fieldset data-testid="satisfaction-picker">
    <legend class="mb-1.5 block text-sm font-medium leading-snug text-slate-700">
      {{ label }} <span class="font-normal text-slate-500">({{ t("common.optional") }})</span>
    </legend>
    <div class="grid grid-cols-5 gap-1.5 sm:gap-2">
      <button
        v-for="level in LEVELS"
        :key="level"
        type="button"
        :aria-pressed="modelValue === level"
        :data-level="level"
        :class="[
          'flex min-h-16 flex-col items-center justify-center gap-0.5 rounded-xl border-2 px-1 py-2 text-center transition-colors duration-150',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2',
          modelValue === level ? ACTIVE[level] : 'border-border bg-background text-slate-700 hover:border-slate-300 hover:bg-muted',
        ]"
        @click="toggle(level)"
      >
        <span class="text-lg font-bold leading-none">{{ level }}</span>
        <span class="text-xs font-medium leading-tight">{{ t(`beneficiaries.satisfactionLevel.${level}`) }}</span>
      </button>
    </div>
    <p class="mt-1.5 text-xs text-muted-foreground">{{ t("beneficiaries.publicSatisfactionHint") }}</p>
  </fieldset>
</template>
