<script setup lang="ts">
import { nextTick, onMounted, ref } from "vue";
import { CircleCheckBig } from "lucide-vue-next";

/** Last screen of a quick flow: a clear "done", what was saved, and what to do next. */
defineProps<{
  title: string;
  /** Short summary lines ("Sara Ahmed · 2 food parcels"). */
  lines?: string[];
}>();

const headingEl = ref<HTMLElement | null>(null);
onMounted(() => void nextTick(() => headingEl.value?.focus({ preventScroll: true })));
</script>

<template>
  <div class="mx-auto flex min-h-full w-full max-w-lg flex-col items-center justify-center py-6 text-center" data-testid="quick-done">
    <div class="pop grid size-24 place-items-center rounded-full bg-v2-done-surface text-v2-done" aria-hidden="true">
      <CircleCheckBig class="size-12" :stroke-width="2.25" />
    </div>
    <h1 ref="headingEl" tabindex="-1" class="mt-5 text-2xl font-semibold tracking-tight text-foreground text-balance outline-none" role="status">
      {{ title }}
    </h1>
    <ul v-if="lines?.length" class="mt-2 space-y-0.5 text-base text-v2-muted">
      <li v-for="line in lines" :key="line">{{ line }}</li>
    </ul>
    <slot />
    <div class="mt-8 flex w-full flex-col gap-3">
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
@keyframes quick-pop {
  from { transform: scale(0.6); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}
@media (prefers-reduced-motion: no-preference) {
  .pop { animation: quick-pop 250ms var(--ease-out); }
}
</style>
