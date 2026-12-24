<script setup lang="ts">
import type { MenuItem } from "~/utils/menu";
import CamGlide from "~/components/ui/CamGlide.vue";

/** One rail entry: icon, label once the rail opens, the opaque "drop" on the current page ; `sub` inside an area. */
defineProps<{ entry: MenuItem; current?: "page"; sub?: boolean }>();
const emit = defineEmits<{ navigate: [] }>();
const { t } = useI18n();
</script>

<template>
  <NuxtLink :to="entry.to" class="cam-rail-item" :class="{ 'cam-rail-item--sub': sub }" :aria-current="current" data-testid="cam-rail-item" @click="emit('navigate')">
    <span class="cam-rail-icon">
      <CamGlide v-if="current" :group="sub ? 'rail-sub' : 'rail'" class="cam-rail-drop" />
      <component :is="entry.icon" :class="sub ? 'size-4' : 'size-[18px]'" :stroke-width="current ? 2.25 : 1.75" aria-hidden="true" />
    </span>
    <span class="cam-rail-label">{{ t(entry.labelKey) }}</span>
  </NuxtLink>
</template>
