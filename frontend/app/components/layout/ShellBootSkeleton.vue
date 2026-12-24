<script setup lang="ts">
import UiSkeleton from "~/components/ui/Skeleton.vue";
import UiSkeletonList from "~/components/ui/SkeletonList.vue";
</script>

<!-- The app shell's first paint (layouts/default.vue → ClientOnly fallback), so the page doesn't flash a lone spinner. -->
<template>
  <!-- The glass design's frame: hidden unless the head script put html.cam on the page; then it replaces the next skeleton
       (cam.css → Boot skeleton), so the flag needs no server round trip and nobody sees the other shell. -->
  <div class="cam-boot cam-field cam-field--rings" aria-busy="true">
    <div class="cam-boot-rail" />
    <div class="cam-column cam-column--rail flex min-h-0 min-w-0 flex-1 flex-col">
      <div class="flex h-14 shrink-0 items-center px-4 lg:h-16 lg:px-6"><UiSkeleton class="h-4 w-40" /></div>
      <div class="cam-sheet min-h-0 flex-1 space-y-4 p-4 md:p-6 lg:p-8"><UiSkeleton class="h-8 w-56" /><UiSkeletonList :rows="4" /></div>
    </div>
    <div class="cam-boot-tabbar" />
  </div>
  <div class="flex h-dvh bg-app-bg" aria-busy="true">
    <div class="hidden w-64 shrink-0 space-y-3 p-5 lg:block xl:w-72">
      <div class="flex items-center gap-3 pb-4"><UiSkeleton class="boot-logo size-10" /><UiSkeleton class="h-4 w-32" /></div>
      <UiSkeleton v-for="i in 9" :key="i" class="boot-item h-8 w-full" />
    </div>
    <div class="flex flex-1 flex-col bg-background lg:my-3 lg:mr-3 boot-frame lg:border lg:border-border">
      <div class="flex h-14 items-center justify-between border-b border-border px-4 lg:h-16 lg:px-6"><UiSkeleton class="h-4 w-40" /><UiSkeleton class="h-9 w-24 rounded-full lg:w-40" /></div>
      <div class="flex-1 space-y-4 p-4 lg:p-8"><UiSkeleton class="h-8 w-56" /><UiSkeletonList :rows="4" /></div>
      <div class="h-16 shrink-0 border-t border-border bg-card lg:hidden" />
    </div>
  </div>
</template>

<!-- Today's shell radii (12 / --radius / 24 px from lg) as plain CSS: the v2 class ratchet keeps new files free of
     off-scale `rounded-*` classes, and this copy must look exactly like the shell it stands in for. -->
<style scoped>
.boot-logo { border-radius: 0.75rem; }
.boot-item { border-radius: var(--radius); }
@media (min-width: 1024px) { .boot-frame { border-radius: 1.5rem; } }
</style>
