<script setup lang="ts">
import { Pin } from "lucide-vue-next";
import { nextTick } from "vue";
import CamRailArea from "~/components/layout/CamRailArea.vue";
import { useCamRailPin } from "~/composables/useCamRailPin";
import { camRailAreaOf, type CamRailEntries } from "~/utils/camRail";
import type { MenuItem } from "~/utils/menu";

/**
 * The floating glass rail: icons collapsed, labels once it opens on hover or keyboard focus (`clip-path`, never
 * `width`); the current entry carries the opaque "drop" and `aria-current`. Each area is a `CamRailArea`: one open at
 * a time, the one holding the current page or the last chosen. The pin keeps the rail open (`useCamRailPin`).
 */
const props = defineProps<{
  entries: CamRailEntries;
  /** `to` of the current entry, if any. */
  current: string | null;
  label: string;
  /** The organization's name; the product name under it is live text (`useBrand()`). */
  brandName: string;
  productName: string;
}>();
const emit = defineEmits<{ navigate: [] }>();
const { t } = useI18n();

const pin = useCamRailPin();
const currentState = (entry: MenuItem) => (entry.to === props.current ? ("page" as const) : undefined);

const listSections = computed(() => props.entries.sections.filter((section) => !section.pinned));
const pinnedAreas = computed(() => props.entries.sections.filter((section) => section.pinned));
const openArea = ref<string | null>(null);
// A navigation into another area opens that one (as the phone menu does); choosing an area's name opens it too.
watch(() => camRailAreaOf(props.entries, props.current), (key) => { if (key) openArea.value = key; }, { immediate: true });
const toggle = (key: string) => { openArea.value = openArea.value === key ? null : key; };
// A long area may hold the current page below the fold of the list: keep it in view.
const list = ref<HTMLElement | null>(null);
watch(() => props.current, async () => {
  await nextTick();
  list.value?.querySelector<HTMLElement>('[aria-current="page"]')?.scrollIntoView?.({ block: "nearest" });
}, { immediate: true });
</script>

<template>
  <nav class="cam-rail" :class="{ 'cam-rail--pinned': pin.pinned.value }" :aria-label="label" data-testid="cam-rail">
    <div class="cam-rail-shadow" aria-hidden="true" />
    <div class="cam-rail-body cam-glass">
      <div class="cam-rail-brand">
        <span class="cam-rail-logo text-v2-brand"><CamLogoMark :size="30" /></span>
        <span class="cam-rail-label cam-rail-brand-text">
          <span class="truncate text-v2-body-sm font-semibold text-v2-strong">{{ brandName }}</span>
          <span class="truncate text-v2-caption text-v2-muted">{{ productName }}</span>
        </span>
      </div>

      <div ref="list" class="cam-rail-list">
        <template v-for="section in listSections" :key="section.key">
          <CamRailArea
            v-if="section.labelKey"
            :section="section"
            :current="current"
            :open="openArea === section.key"
            @toggle="toggle(section.key)"
            @choose="openArea = section.key"
            @navigate="emit('navigate')"
          />
          <div v-else class="cam-rail-group">
            <CamRailLink v-for="entry in section.items" :key="entry.to" :entry="entry" :current="currentState(entry)" @navigate="emit('navigate')" />
          </div>
        </template>
      </div>

      <div class="cam-rail-footer">
        <CamRailArea
          v-for="section in pinnedAreas"
          :key="section.key"
          :section="section"
          :current="current"
          :open="openArea === section.key"
          @toggle="toggle(section.key)"
          @choose="openArea = section.key"
          @navigate="emit('navigate')"
        />
        <CamRailLink v-for="entry in entries.footer" :key="entry.to" :entry="entry" :current="currentState(entry)" @navigate="emit('navigate')" />
        <button
          type="button"
          class="cam-rail-item cam-rail-pin"
          :aria-pressed="pin.pinned.value"
          :aria-label="t('ui.cam.pinRail')"
          data-testid="cam-rail-pin"
          @click="pin.toggle()"
        >
          <span class="cam-rail-icon"><Pin class="size-[18px]" :stroke-width="1.75" aria-hidden="true" /></span>
          <span class="cam-rail-label">{{ t("ui.cam.pinRail") }}</span>
        </button>
      </div>
    </div>
  </nav>
</template>
