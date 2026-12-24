<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { applyThemeColor } from "~/utils/theme";
import AuthLocaleSwitch from "~/components/layout/AuthLocaleSwitch.vue";
import PublicMadeWith from "~/components/outside/PublicMadeWith.vue";

/**
 * What a public page (application form, feedback) wears: the organization's colour on everything inside, the language
 * switch where the page has none, and a small "made with" line under the card. Public pages attach no tokens: this
 * adds no request of its own.
 */
const props = defineProps<{ color?: string; localeSwitch?: boolean }>();

const root = ref<HTMLElement | null>(null);

watch([root, () => props.color], ([el, color]) => el && applyThemeColor(el, color ?? ""), { immediate: true });
onBeforeUnmount(() => {
  if (root.value) applyThemeColor(root.value, "");
});
</script>

<template>
  <div ref="root" data-testid="public-shell">
    <div v-if="localeSwitch" class="mx-auto mb-v2-8 flex max-w-xl justify-end"><AuthLocaleSwitch /></div>
    <slot />
    <PublicMadeWith />
  </div>
</template>
