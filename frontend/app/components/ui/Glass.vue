<script setup lang="ts">
/**
 * Cam's glass surface: blur + saturate, inner light line, top highlight; opaque under "Reduce transparency", `prefers-reduced-transparency` and `prefers-contrast: more`. Only for floating navigation and transient
 * layers (rail, tab bar, menu, toast, palette, a drawer's header), never for tables, forms, long text or cards.
 * Needs `html.cam`. Animate its transform and opacity only, never the blur.
 */
withDefaults(defineProps<{
  /** The element to render. */
  as?: string;
  /** Text sits on it (palette, toast): denser glass. */
  dense?: boolean;
}>(), { as: "div", dense: false });
</script>

<template>
  <component :is="as" class="cam-glass" :class="{ 'cam-glass--dense': dense }"><slot /></component>
</template>
