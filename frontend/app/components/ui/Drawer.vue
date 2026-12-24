<script setup lang="ts">
import { computed, nextTick, provide, ref, useId, watch } from "vue";
import UiCloseButton from "~/components/ui/CloseButton.vue";
import UiCamPanel from "~/components/ui/CamPanel.vue";
import UiDrawerCamHead from "~/components/ui/DrawerCamHead.vue";
import type { RecordPanel } from "~/composables/useRecordPanel";
import { useCamLayer } from "~/composables/useCamLayer";
import { useOverlay } from "~/composables/useOverlay";
import { ACTION_LIST_KEY } from "~/utils/actionList";
import { FORM_SHELL } from "~/composables/useFormShell";
import { panelWidth } from "~/utils/recordPanel";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title?: string;
    side?: "right" | "left";
    /** Tailwind width classes for the panel; give them an `sm:` prefix so phones get the full width. */
    widthClass?: string;
    /** Hide the built-in header; the slot renders its own (must keep a close control). */
    bare?: boolean;
    /** Accessible name when `bare` hides the visible title. */
    label?: string;
    /**
     * The record panel this drawer shows (`useRecordPanel`): ↑/↓ and the header arrows step through the loaded
     * list, and the body is re-created for every record, so nothing revealed in one record carries to the next.
     */
    panel?: RecordPanel;
  }>(),
  { side: "right", widthClass: "sm:w-[480px]", title: undefined, label: undefined, panel: undefined },
);

const emit = defineEmits<{ close: [] }>();

const panelEl = ref<HTMLElement | null>(null);
const titleId = useId();
// Buttons in a drawer opened from an action sheet look like buttons again.
provide(ACTION_LIST_KEY, false);
provide(FORM_SHELL, null);

// The glass design draws a right-hand drawer as its floating panel (bottom sheet on phones); left drawers (navigation) stay.
const cam = useCamLayer();
const camPanel = computed(() => cam.value && props.side === "right");

// The body key follows the record only while open, so a closing panel keeps showing what it showed.
const bodyKey = ref(props.panel?.recordKey.value ?? "");
// A step (a new record while open) re-creates the body; the button or field that had focus went with it. Opening is
// left to the overlay's own first focus (autofocus / first field).
const camLayer = ref<InstanceType<typeof UiCamPanel> | null>(null);
watch(() => [props.open, props.panel?.recordKey.value] as const, ([open, key], [wasOpen]) => {
  if (!open) return;
  const stepped = !!wasOpen && (key ?? "") !== bodyKey.value;
  bodyKey.value = key ?? "";
  if (stepped) void nextTick(() => camLayer.value?.keepFocus());
}, { flush: "sync" });

useOverlay({ open: () => props.open && !camPanel.value, panel: panelEl, onEscape: () => emit("close") });
</script>

<template>
  <UiCamPanel
    v-if="camPanel"
    ref="camLayer"
    :open="open"
    :width="panelWidth(widthClass)"
    :labelledby="!bare && title ? titleId : undefined"
    :label="bare ? label || title : undefined"
    :steppable="!!panel"
    :swipe="panel ? 'close' : 'off'"
    @dismiss="emit('close')"
    @step="(direction: -1 | 1) => panel?.step(direction)"
  >
    <UiDrawerCamHead v-if="!bare" :title-id="titleId" :title="title" :panel="panel" @close="emit('close')" />
    <div :key="bodyKey" class="cam-panel-body" data-testid="cam-panel-body"><slot /></div>
  </UiCamPanel>
  <Teleport v-else to="body">
    <Transition name="drawer" :duration="{ enter: 200, leave: 150 }">
      <div v-if="open" class="fixed inset-0 z-50">
        <div class="drawer-backdrop absolute inset-0 bg-slate-900/30" aria-hidden="true" @click="emit('close')" />
        <!-- A div, not <aside>: role="dialog" is not allowed on <aside> (axe). -->
        <div
          ref="panelEl"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="!bare && title ? titleId : undefined"
          :aria-label="bare ? label || title : undefined"
          tabindex="-1"
          class="drawer-panel absolute inset-y-0 flex w-full flex-col bg-surface-raised pb-safe pt-safe text-card-foreground shadow-2xl outline-none"
          :class="[side === 'right' ? 'from-right right-0 border-l' : 'from-left left-0 border-r', 'border-border', widthClass]"
        >
          <!-- role="none": a dialog's header/footer are not the page's banner/contentinfo landmarks (two stacked dialogs would duplicate them). -->
          <header v-if="!bare" role="none" class="flex shrink-0 items-center justify-between gap-3 border-b border-border px-4 py-3">
            <h2 :id="titleId" class="min-w-0 truncate text-base font-semibold">{{ title }}</h2>
            <UiCloseButton data-testid="drawer-close" @click="emit('close')" />
          </header>
          <slot />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
