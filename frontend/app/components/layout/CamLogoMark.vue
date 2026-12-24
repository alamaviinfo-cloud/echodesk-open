<script setup lang="ts">
/**
 * The product mark, logo B "cradled drop", in `currentColor`.
 * At 20 px and below the two echo arcs fuse, so the small variant draws only the drop and a heavier inner arc.
 * Decorative: the product name next to it is live text from `useBrand()`.
 */
const props = withDefaults(defineProps<{ size?: number }>(), { size: 30 });
const small = computed(() => props.size <= 20);
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 64 64" fill="none" aria-hidden="true" focusable="false" data-testid="cam-logo-mark">
    <template v-if="small">
      <path d="M 12.68 24.82 A 20 20 0 1 0 51.32 24.82" stroke="currentColor" stroke-width="7" />
      <path d="M 32 10 C 35.4 15.6 41.5 22.4 41.5 30 A 9.5 9.5 0 0 1 22.5 30 C 22.5 22.4 28.6 15.6 32 10 Z" fill="currentColor" />
    </template>
    <template v-else>
      <path d="M 8.09 20.09 A 24.75 24.75 0 1 0 55.91 20.09" stroke="currentColor" stroke-width="4.5" stroke-opacity="0.4" />
      <path d="M 17.51 22.62 A 15 15 0 1 0 46.49 22.62" stroke="currentColor" stroke-width="5" />
      <path d="M 32 10 C 34.6 14.5 39.5 20.5 39.5 26.5 A 7.5 7.5 0 0 1 24.5 26.5 C 24.5 20.5 29.4 14.5 32 10 Z" fill="currentColor" />
    </template>
  </svg>
</template>
