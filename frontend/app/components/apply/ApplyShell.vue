<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import PublicBrandHeader from "~/components/public/PublicBrandHeader.vue";
import AuthLocaleSwitch from "~/components/layout/AuthLocaleSwitch.vue";
import { postEmbedHeight } from "~/utils/apply";
import { isClient } from "~/utils/env";
import PublicShell from "~/components/outside/PublicShell.vue";
import { useCamPublicField } from "~/composables/useCamPublicField";

// Frame of the public application pages: no app chrome, the organization's name and logo, the
// language switch. `embed` (iframe on a charity website, `?embed=1`) drops the page background
// and brand row and reports its height to the parent page so the iframe grows with the form.
// `color`: the organization's colour (never on an embedded form, which also has no "made with" line).
// The `locale` slot replaces the language switch (a form offered in several languages switches both).
const props = defineProps<{ embed?: boolean; charityName?: string; logoUrl?: string; color?: string }>();

const root = ref<HTMLElement | null>(null);
let observer: ResizeObserver | null = null;
// The light field in the organization's colour, each card a sheet on it. An embedded form keeps its transparent frame.
const cam = useCamPublicField(root, () => (props.embed ? "" : props.color));
const rootClass = computed(() => {
  if (props.embed) return "bg-transparent px-3 py-3";
  return cam.value ? "cam-field cam-public" : "min-h-screen bg-slate-50 px-4 pb-12 pt-4 pt-safe sm:pt-8";
});

onMounted(() => {
  if (props.embed) {
    // Let the charity's own page show through around the card.
    document.documentElement.style.background = "transparent";
    document.body.style.background = "transparent";
  }
  if (props.embed && root.value && typeof ResizeObserver !== "undefined") {
    observer = new ResizeObserver(() => postEmbedHeight(root.value?.scrollHeight ?? 0));
    observer.observe(root.value);
  }
});
onBeforeUnmount(() => observer?.disconnect());
</script>

<template>
  <div ref="root" :class="rootClass" data-testid="apply-shell">
    <component :is="embed ? 'div' : PublicShell" v-bind="embed ? {} : { color }">
      <main class="mx-auto max-w-xl space-y-4">
        <div class="flex items-start justify-between gap-3">
          <PublicBrandHeader v-if="charityName && !embed" :name="charityName" :logo-url="logoUrl" class="!mb-0 min-w-0" />
          <slot name="locale"><AuthLocaleSwitch class="ms-auto shrink-0" /></slot>
        </div>
        <slot />
      </main>
    </component>
  </div>
</template>
