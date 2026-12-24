<script setup lang="ts">
// "Step 2 / 3" with a bar, for long application forms shown in steps.
const props = defineProps<{ step: number; total: number }>();
const { t } = useI18n();
const percent = computed(() => Math.round(((props.step + 1) / props.total) * 100));
</script>

<template>
  <div class="space-y-1.5" data-testid="apply-progress">
    <p class="text-sm font-medium text-slate-600">{{ t("apply.stepOf", { step: step + 1, total }) }}</p>
    <div
      class="h-2 overflow-hidden rounded-full bg-slate-200"
      role="progressbar"
      :aria-valuenow="step + 1"
      aria-valuemin="1"
      :aria-valuemax="total"
      :aria-label="t('apply.stepOf', { step: step + 1, total })"
    >
      <div class="h-full rounded-full bg-primary-600 transition-transform duration-200 ease-out origin-left" :style="{ transform: `scaleX(${percent / 100})` }" />
    </div>
  </div>
</template>
