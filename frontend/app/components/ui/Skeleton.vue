<script setup lang="ts">
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

defineProps<{
  class?: string;
}>();
// A calm opacity pulse (1.4 s, none under reduced motion) from `cam-ui.css`.
// Both looks fade in only after 200 ms (`skeleton-delay`), so a fast load never flashes one.
const cam = useCamUi();
</script>

<template>
  <div
    :class="cam ? cn('cam-skeleton skeleton-delay', $props.class) : cn(
      'skeleton-delay animate-pulse rounded-md bg-skeleton',
      $props.class
    )"
  />
</template>
