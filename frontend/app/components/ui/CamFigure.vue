<script setup lang="ts">
import { computed, ref } from "vue";
import { useCamFigures } from "~/composables/useCamFigures";

/**
 * One figure that counts: counts up when it first comes into view, rolls to a new value when it
 * changes (`rollOnly`: only the change, for a small count such as a tab's; `duration`: the longest it may take). At rest, and under reduced motion, it is
 * just `text`. While it moves the exact `text` stays in place unseen: it keeps the final width (nothing beside the
 * figure shifts), it is what assistive technology reads and what a copy carries; the moving digits lie over it.
 */
const props = withDefaults(defineProps<{ value: number; text: string; format?: (n: number) => string; rollOnly?: boolean; duration?: number }>(), { format: undefined, rollOnly: false, duration: undefined });
const el = ref<HTMLElement | null>(null);
const figures = useCamFigures(el, () => [Number.isFinite(props.value) ? props.value : 0], { countIn: !props.rollOnly, duration: props.duration });
const display = computed(() => {
  const n = figures.shown.value[0] ?? 0;
  return props.format ? props.format(n) : String(n);
});
</script>

<template>
  <span ref="el" class="relative inline-block tabular-nums"><template v-if="figures.moving.value"><span class="opacity-0">{{ text }}</span><span aria-hidden="true" class="absolute inset-0 select-none whitespace-nowrap">{{ display }}</span></template><template v-else>{{ text }}</template></span>
</template>
