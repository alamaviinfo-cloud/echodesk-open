<script setup lang="ts">
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

defineProps<{
  for?: string;
  class?: string;
}>();
const cam = useCamUi();
</script>

<template>
  <label
    :for="$props.for"
    :class="cam ? cn('block cam-label peer-disabled:cursor-not-allowed peer-disabled:opacity-70', $props.class) : cn('block text-sm font-medium leading-snug text-foreground peer-disabled:cursor-not-allowed peer-disabled:opacity-70', $props.class)"
  >
    <slot />
  </label>
</template>
