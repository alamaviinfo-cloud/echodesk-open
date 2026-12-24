<script setup lang="ts">
import { CornerDownLeft, Search } from "lucide-vue-next";
import { useOverlay } from "~/composables/useOverlay";
import { isClient } from "~/utils/env";
import { sectionOffsets, type PaletteSection } from "~/utils/commandPalette";

/**
 * ⌘K: a dense-glass layer over the scrim, near the top from `md`, a sheet
 * from the top below it (sized to the visual viewport, so the on-screen keyboard never covers the list). Rows, order
 * and keys come from `CommandPalette`; this only draws them. Esc, Tab and focus return are `useOverlay`'s.
 */
const props = defineProps<{
  open: boolean;
  sections: PaletteSection[];
  activeIndex: number;
  /** Opened by ⌘K → a 100 ms fade only; by pointer it also rises from .96. */
  openedBy: "key" | "pointer";
}>();
const query = defineModel<string>("query", { required: true });
const emit = defineEmits<{ close: []; navigate: [event: KeyboardEvent]; hover: [index: number] }>();

const { t } = useI18n();
const panel = ref<HTMLElement | null>(null);
useOverlay({ open: () => props.open, panel, onEscape: () => emit("close"), keepFocusInside: true });

const offsets = computed(() => sectionOffsets(props.sections));
const count = computed(() => props.sections.reduce((sum, section) => sum + section.items.length, 0));

// The keyboard shrinks the visual viewport, not the layout one (iOS keeps `dvh`): the sheet follows it.
const viewportHeight = ref<number | null>(null);
const measure = () => (viewportHeight.value = window.visualViewport?.height ?? null);
watch(
  () => props.open,
  (open) => {
    const viewport = isClient ? window.visualViewport : null;
    if (!viewport) return;
    if (open) {
      measure();
      viewport.addEventListener("resize", measure);
    } else viewport.removeEventListener("resize", measure);
  },
  { immediate: true },
);
onBeforeUnmount(() => (isClient ? window.visualViewport?.removeEventListener("resize", measure) : undefined));
const rootStyle = computed(() => (viewportHeight.value ? { "--cam-palette-vh": `${viewportHeight.value}px` } : undefined));
</script>

<template>
  <Teleport to="body">
    <Transition name="cam-palette" :duration="{ enter: openedBy === 'key' ? 100 : 160, leave: 100 }">
      <div v-if="open" class="cam-palette-root" :class="`cam-palette-root--${openedBy}`" :style="rootStyle" data-testid="cam-palette">
        <div class="cam-palette-scrim" aria-hidden="true" @click="emit('close')" />
        <div
          ref="panel"
          role="dialog"
          aria-modal="true"
          :aria-label="t('commandPalette.label')"
          tabindex="-1"
          class="cam-palette cam-glass cam-glass--dense"
          @keydown="emit('navigate', $event)"
        >
          <div class="cam-palette-input">
            <Search class="size-5 shrink-0" aria-hidden="true" />
            <input
              v-model="query"
              type="search"
              maxlength="200"
              autocomplete="off"
              spellcheck="false"
              enterkeyhint="go"
              data-autofocus
              role="combobox"
              aria-expanded="true"
              aria-controls="command-results"
              aria-autocomplete="list"
              :aria-activedescendant="count ? `cmd-${activeIndex}` : undefined"
              :aria-label="t('commandPalette.placeholder')"
              :placeholder="t('commandPalette.placeholder')"
              class="cam-palette-field"
            />
            <kbd class="cam-palette-kbd cam-palette-desktop">Esc</kbd>
          </div>
          <div id="command-results" role="listbox" :aria-label="t('commandPalette.results')" class="cam-palette-results custom-scrollbar" data-testid="command-results">
            <p v-if="!count" class="cam-palette-empty">
              {{ t("common.noResults") }}
            </p>
            <div v-for="(section, s) in sections" :key="section.key" role="group" :aria-labelledby="`cmd-group-${section.key}`" :data-testid="`command-section-${section.key}`">
              <div :id="`cmd-group-${section.key}`" role="presentation" class="cam-palette-group">{{ t(`commandPalette.sections.${section.key}`) }}</div>
              <div
                v-for="(entry, i) in section.items"
                :id="`cmd-${offsets[s]! + i}`"
                :key="entry.key"
                role="option"
                :aria-selected="offsets[s]! + i === activeIndex"
                class="cam-palette-row"
                :data-testid="`command-entry-${entry.key}`"
                @mousemove="offsets[s]! + i !== activeIndex && emit('hover', offsets[s]! + i)"
                @click="entry.run()"
              >
                <span class="cam-palette-icon" aria-hidden="true"><component :is="entry.icon" class="size-4" /></span>
                <!-- `bdi` isolates each text's own direction; the cells keep the page's, so RTL aligns them to the start. -->
                <span class="cam-palette-label"><bdi>{{ entry.label }}</bdi></span>
                <span v-if="entry.detail" class="cam-palette-detail"><bdi>{{ entry.detail }}</bdi></span>
                <CornerDownLeft v-if="offsets[s]! + i === activeIndex" class="cam-palette-enter rtl:-scale-x-100" aria-hidden="true" />
              </div>
            </div>
          </div>
          <div class="cam-palette-foot cam-palette-desktop" aria-hidden="true">
            <span><kbd class="cam-palette-kbd">↑</kbd><kbd class="cam-palette-kbd">↓</kbd> {{ t("commandPalette.hints.move") }}</span>
            <span><kbd class="cam-palette-kbd">↵</kbd> {{ t("commandPalette.hints.open") }}</span>
            <span><kbd class="cam-palette-kbd">Esc</kbd> {{ t("commandPalette.hints.close") }}</span>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
