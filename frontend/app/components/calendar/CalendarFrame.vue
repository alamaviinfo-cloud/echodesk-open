<script setup lang="ts">
import { ChevronLeft, ChevronRight } from "lucide-vue-next";

/**
 * Glass calendar frame: ‹ › · the period's name · Today on the
 * start side, the page's own controls (`#end`) on the end side, the grid below. Every calendar screen gives only the
 * cells, the panel and its one primary; the frame is the same.
 */
defineProps<{ period: string; prevLabel: string; nextLabel: string }>();
const emit = defineEmits<{ prev: []; next: []; today: [] }>();
const { t } = useI18n();
</script>

<template>
  <div data-testid="calendar-frame">
    <div class="mb-v2-16 flex flex-wrap items-center gap-v2-12">
      <div class="flex items-center gap-v2-4">
        <UiIconButton data-testid="calendar-prev" :label="prevLabel" @click="emit('prev')">
          <ChevronLeft class="size-5 rtl:-scale-x-100" />
        </UiIconButton>
        <UiIconButton data-testid="calendar-next" :label="nextLabel" @click="emit('next')">
          <ChevronRight class="size-5 rtl:-scale-x-100" />
        </UiIconButton>
        <h2 class="mx-v2-8 text-v2-title sm:min-w-[12ch] font-v2-strong capitalize tabular-nums" aria-live="polite" data-testid="calendar-period">
          {{ period }}
        </h2>
        <UiButton variant="outline" size="sm" data-testid="calendar-today" @click="emit('today')">{{ t("tasks.today") }}</UiButton>
      </div>
      <div class="ms-auto flex flex-wrap items-center gap-v2-12"><slot name="end" /></div>
    </div>
    <slot />
  </div>
</template>
