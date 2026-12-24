<script setup lang="ts">
import { computed } from "vue";
import type { StatusFamily } from "~/utils/status";
import { STATUS_RING } from "~/utils/statusRing";

/** The glass ring of a status family (utils/statusRing.ts); decoration beside the status word. */
const props = defineProps<{ family: StatusFamily }>();
const ring = computed(() => STATUS_RING[props.family] ?? STATUS_RING.draft);
</script>

<template>
  <svg class="cam-state-ring" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" focusable="false" :data-ring="ring.shape">
    <component :is="part.tag" v-for="(part, index) in ring.parts" :key="index" v-bind="part.attrs" />
  </svg>
</template>
