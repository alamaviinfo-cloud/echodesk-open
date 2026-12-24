<script setup lang="ts">
import { computed, resolveComponent } from "vue";
import type { RouteLocationRaw } from "vue-router";

/**
 * The primary cell of a `UiDataList` row: a link (`to`), a button (`clickable`) or plain text. On cards it is
 * `stretched`, so the whole card opens the row while checkboxes and actions sit above it (`relative z-10`).
 */
const props = defineProps<{ to?: RouteLocationRaw; clickable?: boolean; stretched?: boolean }>();
const emit = defineEmits<{ open: [] }>();

const tag = computed(() => (props.to ? resolveComponent("NuxtLink") : props.clickable ? "button" : "span"));
const interactive = computed(() => !!props.to || props.clickable);
const STRETCH = "after:absolute after:inset-0 after:rounded-v2-lg after:content-['']";
const LOOK = "rounded-v2-sm text-start font-v2-strong text-v2-strong hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
</script>

<template>
  <component
    :is="tag"
    :to="to"
    :type="!to && clickable ? 'button' : undefined"
    data-testid="data-list-open"
    :class="[interactive ? LOOK : '', interactive && stretched ? STRETCH : '']"
    @click="!to && clickable ? emit('open') : undefined"
  >
    <slot />
  </component>
</template>
