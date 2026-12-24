<script setup lang="ts">
import { ref } from "vue";
import { useCamFlip } from "~/composables/useCamFlip";

/**
 * A grid of record cards: as many columns as fit, never a card narrower than its minimum, one
 * column on phones. Children are `<li>`s, usually each holding a `UiRecordCard`. In the glass design the cards slide to their
 * new places when a filter or a sort changes the grid (up to 50 cards).
 */
withDefaults(defineProps<{
  label: string;
  /** `md` ≈ 17.5rem cards (records with a few facts), `sm` ≈ 15rem (small tiles such as modules). */
  size?: "sm" | "md";
}>(), { size: "md" });
const grid = ref<HTMLElement | null>(null);
useCamFlip(() => grid.value);
</script>

<template>
  <ul
    ref="grid"
    role="list"
    :aria-label="label"
    class="grid items-stretch gap-v2-16"
    :class="size === 'sm' ? 'grid-cols-[repeat(auto-fill,minmax(min(15rem,100%),1fr))]' : 'grid-cols-[repeat(auto-fill,minmax(min(17.5rem,100%),1fr))]'"
    data-testid="card-grid"
  >
    <slot />
  </ul>
</template>
