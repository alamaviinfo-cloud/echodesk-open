<script setup lang="ts">
import { ChevronDown } from "lucide-vue-next";
import { useId } from "vue";
import { camRailAreaState, type CamRailSection } from "~/utils/camRail";
import CamRailLink from "~/components/layout/CamRailLink.vue";
import CamGlide from "~/components/ui/CamGlide.vue";

/**
 * One area of the rail: its name opens the area's home page (or, without one, its list), the
 * chevron folds its entries out under it, as the phone menu does. A closed list is inert. The list stays drawn while
 * the rail is narrow (icons only), so opening the rail never moves what is under the pointer.
 */
const props = defineProps<{ section: CamRailSection; current: string | null; open: boolean }>();
const emit = defineEmits<{ toggle: []; choose: []; navigate: [] }>();
const { t } = useI18n();
const listId = useId();

const label = computed(() => t(props.section.labelKey ?? ""));
const state = computed(() => camRailAreaState(props.section, props.current));
</script>

<template>
  <div class="cam-rail-area" :data-open="open" role="group" :aria-label="label" :data-testid="`cam-rail-area-${section.key}`">
    <div class="cam-rail-area-row">
      <NuxtLink
        v-if="section.to"
        :to="section.to"
        class="cam-rail-item"
        :aria-current="state"
        data-testid="cam-rail-area-link"
        @click="emit('choose'); emit('navigate')"
      >
        <span class="cam-rail-icon">
          <CamGlide v-if="state" group="rail" class="cam-rail-drop" />
          <component :is="section.icon" class="size-[18px]" :stroke-width="state ? 2.25 : 1.75" aria-hidden="true" />
        </span>
        <span class="cam-rail-label">{{ label }}</span>
      </NuxtLink>
      <button
        v-else
        type="button"
        class="cam-rail-item"
        :aria-expanded="open"
        :aria-controls="listId"
        data-testid="cam-rail-area-toggle"
        @click="emit('toggle')"
      >
        <span class="cam-rail-icon">
          <CamGlide v-if="state" group="rail" class="cam-rail-drop" />
          <component :is="section.icon" class="size-[18px]" :stroke-width="state ? 2.25 : 1.75" aria-hidden="true" />
        </span>
        <span class="cam-rail-label">{{ label }}</span>
        <span class="cam-rail-label ms-auto me-3 flex" aria-hidden="true">
          <ChevronDown class="cam-rail-chevron-icon size-3.5" />
        </span>
      </button>
      <button
        v-if="section.to"
        type="button"
        class="cam-rail-chevron cam-rail-label"
        :aria-expanded="open"
        :aria-controls="listId"
        :aria-label="t('ui.cam.toggleArea', { area: label })"
        data-testid="cam-rail-area-toggle"
        @click="emit('toggle')"
      >
        <ChevronDown class="cam-rail-chevron-icon size-3.5" aria-hidden="true" />
      </button>
    </div>
    <div :id="listId" class="cam-rail-sub collapse-grid" :data-open="open" :inert="!open">
      <div class="cam-rail-sub-list">
        <CamRailLink
          v-for="entry in section.items"
          :key="entry.to"
          :entry="entry"
          :current="entry.to === current ? 'page' : undefined"
          sub
          @navigate="emit('navigate')"
        />
      </div>
    </div>
  </div>
</template>
