<script setup lang="ts">
import type { MenuItem } from "~/utils/menu";

/** An area's entries in the phone/sidebar menu, folded away while closed (then inert: out of the tab order); the look is `AppMenu`'s. */
defineProps<{
  id: string;
  items: MenuItem[];
  open: boolean;
  current: string | null;
  linkClass: (current: boolean) => string;
  iconClass: (current: boolean) => string;
}>();
const emit = defineEmits<{ navigate: [] }>();
const { t } = useI18n();
</script>

<template>
  <div :id="id" class="collapse-grid" :data-open="open" :inert="!open">
    <ul class="space-y-0.5 py-0.5 ps-4">
      <li v-for="item in items" :key="item.to">
        <NuxtLink
          :to="item.to"
          :class="linkClass(item.to === current)"
          :aria-current="item.to === current ? 'page' : undefined"
          :tabindex="open ? undefined : -1"
          @click="emit('navigate')"
        >
          <component :is="item.icon" class="size-[18px] shrink-0" :class="iconClass(item.to === current)" aria-hidden="true" />
          <span class="min-w-0 flex-1 truncate">{{ t(item.labelKey) }}</span>
        </NuxtLink>
      </li>
    </ul>
  </div>
</template>
