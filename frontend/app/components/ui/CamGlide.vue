<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { camGlideEnter, camGlideLeave } from "~/utils/camMotion";

/**
 * A marker that travels: render it with `v-if` on the current entry only; when it moves to another
 * entry of the same `group` it glides from the old place on the spring (shared-element FLIP) instead of popping.
 * Classes and styles fall through to the span.
 */
const props = withDefaults(defineProps<{ group: string; easing?: string }>(), { easing: "--cam-ease-spring" });
const el = ref<HTMLElement | null>(null);
onMounted(() => camGlideEnter(props.group, el.value, props.easing));
onBeforeUnmount(() => camGlideLeave(props.group, el.value));
</script>

<template>
  <span ref="el" aria-hidden="true"><slot /></span>
</template>
