<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import type { MenuAreaKey, MenuItem } from "~/utils/menu";
import { cn } from "~/utils/cn";
import AppMenuFold from "~/components/layout/AppMenuFold.vue";

/**
 * The menu on phones: Home, the areas, Settings at the bottom. Only one area is open: the one holding the current
 * page, or the one last chosen. Settings is a link with its own entries folded under a chevron, as on the desktop rail.
 */
const emit = defineEmits<{ navigate: [] }>();

const { t } = useI18n();
const { menu, active } = useMenu();

const chosen = ref<MenuAreaKey | null>(null);
// A navigation into another area opens that one.
watch(() => active.value?.area?.key, (key) => { if (key) chosen.value = key; }, { immediate: true });

function toggle(key: MenuAreaKey) {
  chosen.value = chosen.value === key ? null : key;
}

const current = computed(() => active.value?.item.to ?? null);
const linkClass = (current: boolean) =>
  cn(
    "group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
    current ? "bg-primary-600 text-white shadow-sm shadow-primary-600/20" : "text-muted-foreground hover:bg-surface-hover/60 hover:text-foreground",
  );

const iconClass = (current: boolean) => (current ? "text-white" : "text-muted-foreground group-hover:text-primary-600");
const areas = computed(() => menu.value.areas.filter((area) => area.key !== "settings"));
const settingsArea = computed(() => menu.value.areas.find((area) => area.key === "settings") ?? null);
const isCurrent = (item: MenuItem) => current.value === item.to;
const areaButton = "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-semibold text-foreground transition-colors duration-150 hover:bg-surface-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
const chevronButton = "grid size-9 shrink-0 place-items-center rounded-v2-md text-muted-foreground transition-colors duration-150 hover:bg-surface-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
</script>

<template>
  <nav class="custom-scrollbar flex flex-1 flex-col overflow-y-auto px-3 pb-4" data-testid="menu">
    <NuxtLink
      v-if="menu.home"
      :to="menu.home.to"
      :class="linkClass(isCurrent(menu.home))"
      :aria-current="isCurrent(menu.home) ? 'page' : undefined"
      data-testid="menu-home"
      @click="emit('navigate')"
    >
      <component :is="menu.home.icon" class="size-[18px] shrink-0" :class="iconClass(isCurrent(menu.home))" aria-hidden="true" />
      <span class="min-w-0 flex-1 truncate">{{ t(menu.home.labelKey) }}</span>
    </NuxtLink>

    <ul class="mt-2 space-y-0.5">
      <li v-for="area in areas" :key="area.key">
        <button
          type="button"
          :class="areaButton"
          :aria-expanded="chosen === area.key"
          :aria-controls="`menu-area-${area.key}`"
          :data-testid="`menu-area-${area.key}`"
          @click="toggle(area.key)"
        >
          <component :is="area.icon" class="size-[18px] shrink-0 text-muted-foreground" aria-hidden="true" />
          <span class="min-w-0 flex-1 truncate text-start">{{ t(area.labelKey) }}</span>
          <ChevronDown class="size-3.5 text-muted-foreground transition-transform duration-200" :class="chosen === area.key ? '' : '-rotate-90'" aria-hidden="true" />
        </button>
        <AppMenuFold :id="`menu-area-${area.key}`" :items="area.items" :open="chosen === area.key" :current="current" :link-class="linkClass" :icon-class="iconClass" @navigate="emit('navigate')" />
      </li>
    </ul>

    <div v-if="menu.settings || settingsArea" class="mt-auto border-t border-border pt-3">
      <AppMenuFold
        v-if="settingsArea"
        id="menu-area-settings"
        :items="settingsArea.items"
        :open="chosen === 'settings'"
        :current="current"
        :link-class="linkClass"
        :icon-class="iconClass"
        @navigate="emit('navigate')"
      />
      <div class="flex items-center gap-1">
        <NuxtLink
          v-if="menu.settings"
          :to="menu.settings.to"
          class="min-w-0 flex-1"
          :class="linkClass(isCurrent(menu.settings))"
          :aria-current="isCurrent(menu.settings) ? 'page' : undefined"
          data-testid="menu-settings"
          @click="emit('navigate')"
        >
          <component :is="menu.settings.icon" class="size-[18px] shrink-0" :class="iconClass(isCurrent(menu.settings))" aria-hidden="true" />
          <span class="min-w-0 flex-1 truncate">{{ t(menu.settings.labelKey) }}</span>
        </NuxtLink>
        <button
          v-if="settingsArea"
          type="button"
          :class="menu.settings ? chevronButton : areaButton"
          :aria-expanded="chosen === 'settings'"
          aria-controls="menu-area-settings"
          :aria-label="menu.settings ? t('ui.cam.toggleArea', { area: t(settingsArea.labelKey) }) : undefined"
          data-testid="menu-area-settings"
          @click="toggle('settings')"
        >
          <template v-if="!menu.settings">
            <component :is="settingsArea.icon" class="size-[18px] shrink-0 text-muted-foreground" aria-hidden="true" />
            <span class="min-w-0 flex-1 truncate text-start">{{ t(settingsArea.labelKey) }}</span>
          </template>
          <ChevronDown class="size-3.5 text-muted-foreground transition-transform duration-200" :class="chosen === 'settings' ? '' : 'rotate-180'" aria-hidden="true" />
        </button>
      </div>
    </div>
  </nav>
</template>
