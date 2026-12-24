<script setup lang="ts">
import { ref } from "vue";
import { ChevronDown } from "lucide-vue-next";

/**
 * Below `lg`: the photographed page sits above the field cards and
 * folds away with one button, so the fields can be worked on a phone; from `lg` it is always beside them. Folding only
 * hides the page (the same link, nothing read again).
 */
const { t } = useI18n();
const open = ref(true);
</script>

<template>
  <div class="space-y-v2-8" data-testid="photo-import-cam-fold">
    <UiButton
      variant="ghost"
      size="sm"
      class="lg:hidden"
      :aria-expanded="open"
      aria-controls="photo-import-cam-page"
      data-testid="photo-import-cam-fold-toggle"
      @click="open = !open"
    >
      <ChevronDown class="size-4 transition-transform duration-150" :class="open ? 'rotate-180' : undefined" aria-hidden="true" />
      {{ t(open ? "photoImport.cam.hidePage" : "photoImport.cam.showPage") }}
    </UiButton>
    <div id="photo-import-cam-page" :class="open ? undefined : 'hidden lg:block'">
      <slot />
    </div>
  </div>
</template>
