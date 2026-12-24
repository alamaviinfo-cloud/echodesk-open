<script setup lang="ts">
import { computed } from "vue";
import { useSurveyChrome } from "~/composables/useSurveyChrome";

// "Section 2 / 4" and a bar: how far the person is (visible sections only).
const props = defineProps<{ current: number; total: number }>();
const st = useSurveyChrome();
const percent = computed(() => Math.round((props.current / Math.max(1, props.total)) * 100));
</script>

<template>
  <div class="space-y-1.5" data-testid="survey-progress">
    <p class="text-sm font-medium text-muted-foreground">{{ st("surveys.renderer.progress", { current, total }) }}</p>
    <div class="h-1.5 overflow-hidden rounded-full bg-control-track" role="progressbar" :aria-valuenow="current" aria-valuemin="1" :aria-valuemax="total">
      <div class="h-full origin-left bg-primary transition-transform duration-200 rtl:origin-right" :style="{ transform: `scaleX(${percent / 100})` }" />
    </div>
  </div>
</template>
