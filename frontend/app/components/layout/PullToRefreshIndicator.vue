<script setup lang="ts">
import { RefreshCw } from "lucide-vue-next";
import { pullProgress } from "~/utils/pullToRefresh";

/**
 * The round arrow that follows a pull at the top of the page scroller and spins
 * while the refresh runs. Zero height and sticky, so it never shifts the page.
 */
const props = defineProps<{ distance: number; pulling: boolean; refreshing: boolean }>();
const { t } = useI18n();
const progress = computed(() => pullProgress(props.distance));
</script>

<template>
  <div class="pointer-events-none sticky top-0 z-30 flex h-0 justify-center" data-testid="ptr-indicator">
    <div
      v-show="distance > 0 || refreshing"
      class="grid size-10 place-items-center rounded-full border border-border bg-card text-primary-600 shadow-md"
      :class="pulling ? '' : 'transition-transform duration-200 ease-out'"
      :style="{ transform: `translateY(${distance - 48}px)`, opacity: refreshing ? 1 : Math.max(0.3, progress) }"
      aria-hidden="true"
    >
      <RefreshCw class="size-5" :class="refreshing && 'animate-spin'" :style="refreshing ? undefined : { transform: `rotate(${progress * 270}deg)` }" />
    </div>
    <span class="sr-only" role="status">{{ refreshing ? t("mobile.refreshing") : "" }}</span>
  </div>
</template>
