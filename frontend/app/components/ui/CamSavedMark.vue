<script setup lang="ts">
/**
 * `UiButton :saved`: the label and "✓ Kaydedildi" share one grid cell, so the button is
 * as wide as the wider of the two and keeps that width when the confirmation shows. The tick draws in 240 ms in
 * the glass design (`cam-ui-moments.css`); the swap itself is a 100 ms fade.
 */
defineProps<{ saved: boolean }>();
const { t } = useI18n();
</script>

<template>
  <span class="inline-grid items-center justify-items-center">
    <span class="inline-flex items-center gap-2 transition-opacity duration-100 [grid-area:1/1]" :class="saved ? 'opacity-0' : ''" :aria-hidden="saved || undefined">
      <slot />
    </span>
    <span
      class="inline-flex items-center gap-1.5 transition-opacity duration-100 [grid-area:1/1]"
      :class="saved ? '' : 'opacity-0'"
      :aria-hidden="!saved || undefined"
      data-testid="button-saved"
    >
      <svg class="cam-saved-tick size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path pathLength="1" d="M4.5 12.5l5 5L19.5 7" />
      </svg>
      {{ t("common.saved") }}
    </span>
  </span>
</template>
