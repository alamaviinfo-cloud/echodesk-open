<script setup lang="ts">
/**
 * The status sheets' picture: three faint echo rings around one ring that
 * says the state: a drop inside (first use: nothing here yet), a broken ring (no such page) or a lock (no permission).
 * Rings are paths so `camDraw` can draw them in; the broken ring is a `<circle>` (its dashes stay as drawn).
 */
defineProps<{ kind: "empty" | "notFound" | "forbidden" }>();

const ring = (r: number) => `M${100 - r} 100a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
const ECHOES = [88, 68, 50].map(ring);
const CORE = ring(34);
</script>

<template>
  <svg class="cam-rings" viewBox="0 0 200 200" aria-hidden="true" :data-kind="kind">
    <path v-for="d in ECHOES" :key="d" class="cam-rings-echo" :d="d" stroke-width="1.25" />
    <circle v-if="kind === 'notFound'" class="cam-rings-core" cx="100" cy="100" r="34" pathLength="1" stroke-width="2" stroke-dasharray=".08 .05" />
    <path v-else class="cam-rings-core" :d="CORE" stroke-width="2" />
    <path v-if="kind === 'empty'" class="cam-rings-drop" d="M100 82c8 10 13 17 13 24a13 13 0 0 1-26 0c0-7 5-14 13-24Z" />
    <path v-if="kind === 'forbidden'" class="cam-rings-core" d="M89 99v-6a11 11 0 0 1 22 0v6M86 99h28v18H86Z" stroke-width="2" stroke-linejoin="round" />
  </svg>
</template>
