<script setup lang="ts">
import { computed, provide, ref, useId } from "vue";
import UiCloseButton from "~/components/ui/CloseButton.vue";
import UiCamPanel from "~/components/ui/CamPanel.vue";
import { useCamLayer } from "~/composables/useCamLayer";
import { useOverlay } from "~/composables/useOverlay";
import { useModalGuard } from "~/composables/useModalGuard";
import { useSheetDrag } from "~/composables/useSheetDrag";
import { ACTION_LIST_KEY } from "~/utils/actionList";
import { FORM_SHELL } from "~/composables/useFormShell";
import { mediaBelow } from "~/utils/breakpoints";
import { CAM_MODAL_WIDTH } from "~/utils/recordPanel";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title?: string;
    description?: string;
    size?: "sm" | "md" | "lg" | "xl" | "full";
    /** Backdrop clicks don't close (multi-step forms); Esc and × still do. */
    persistent?: boolean;
    /** Force the "discard changes?" question on close (see also `guard`). */
    dirty?: boolean;
    /**
     * Treat any typing inside the modal as unsaved work, so a stray backdrop
     * click or Esc can't wipe a half-filled form. Search/filter fields and
     * anything inside [data-dirty-ignore] don't count. Off for pickers.
     */
    guard?: boolean;
    hideClose?: boolean;
    /** Stacking layer; confirm dialogs sit above regular modals. */
    layer?: "base" | "top";
    /** In the glass design: the confirmation card is dense glass (short text and buttons only, never a form). */
    glass?: boolean;
  }>(),
  { size: "md", layer: "base", guard: true },
);

const emit = defineEmits<{ close: [] }>();

const panel = ref<HTMLElement | null>(null);
const titleId = useId();
const descriptionId = useId();
// Buttons in a dialog opened from an action sheet look like buttons again.
provide(ACTION_LIST_KEY, false);
provide(FORM_SHELL, null);

const SIZES = {
  sm: "sm:max-w-sm",
  md: "sm:max-w-lg",
  lg: "sm:max-w-2xl",
  xl: "sm:max-w-4xl",
  full: "sm:max-w-6xl",
} as const;

const panelClass = computed(() => SIZES[props.size]);
const { isDirty, onPanelInput, requestClose } = useModalGuard(props, () => emit("close"));

// `md`–`xl` are the side panel, `sm` the bottom confirmation, `full` stays centred.
const cam = useCamLayer();
const camMode = computed(() => cam.value && props.size !== "full");
const camVariant = computed(() => (props.size === "sm" ? "confirm" : "side"));
// A persistent dialog (recovery codes) never closes by a swipe; unsaved input asks first and the sheet springs back.
const camSwipe = computed(() => (props.persistent ? "off" : isDirty.value ? "ask" : "close"));

useOverlay({ open: () => props.open && !camMode.value, panel, onEscape: () => requestClose("escape") });

// Phones show the dialog as a bottom sheet: swiping it down is the same as ×, so
// unsaved input still asks first (the sheet springs back while it asks).
const isPhone = () => typeof window !== "undefined" && !!window.matchMedia?.(mediaBelow("sm")).matches;
const drag = useSheetDrag(panel, {
  enabled: isPhone,
  onDismiss: () => {
    const slideOut = !isDirty.value;
    void requestClose("swipe");
    return slideOut;
  },
});
</script>

<template>
  <UiCamPanel
    v-if="camMode"
    :open="open"
    :variant="camVariant"
    :width="CAM_MODAL_WIDTH[size]"
    :labelledby="title ? titleId : undefined"
    :describedby="description ? descriptionId : undefined"
    :layer="layer"
    :swipe="camSwipe"
    :glass="glass"
    @dismiss="requestClose"
    @field-input="onPanelInput"
  >
    <header v-if="title" role="none" class="cam-panel-head" :class="camVariant === 'side' ? 'cam-glass cam-glass--dense' : ''">
      <div class="min-w-0 flex-1">
        <h2 :id="titleId" class="text-v2-title-sm font-v2-strong text-v2-strong">{{ title }}</h2>
        <p v-if="description" :id="descriptionId" class="mt-0.5 text-v2-body-sm text-v2-muted">{{ description }}</p>
      </div>
      <UiCloseButton v-if="!hideClose" class="-me-1" data-testid="modal-close" @click="requestClose('button')" />
    </header>
    <UiCloseButton v-else-if="!hideClose" class="absolute end-3 top-3 z-10" data-testid="modal-close" @click="requestClose('button')" />
    <div class="cam-panel-body">
      <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain p-5 sm:p-6"><slot /></div>
      <footer v-if="$slots.footer" role="none" class="cam-panel-foot"><slot name="footer" /></footer>
    </div>
  </UiCamPanel>
  <Teleport v-else to="body">
    <Transition name="modal" :duration="{ enter: 200, leave: 120 }">
      <div
        v-if="open"
        class="fixed inset-0 flex items-end justify-center sm:items-center sm:p-6"
        :class="layer === 'top' ? 'z-[70]' : 'z-50'"
      >
        <div class="modal-backdrop absolute inset-0 bg-slate-900/40" aria-hidden="true" @click="requestClose('backdrop')" />
        <div
          ref="panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="title ? titleId : undefined"
          :aria-describedby="description ? descriptionId : undefined"
          tabindex="-1"
          class="modal-panel relative flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-2xl border border-border bg-surface-raised text-card-foreground shadow-2xl shadow-slate-900/20 outline-none sm:max-h-[88vh] sm:rounded-2xl"
          :class="panelClass"
          :style="drag.style.value"
          @input="onPanelInput"
          @change="onPanelInput"
        >
          <div class="flex shrink-0 justify-center pt-2 sm:hidden" aria-hidden="true" data-testid="sheet-handle">
            <span class="h-1.5 w-10 rounded-full bg-control-track" />
          </div>
          <!-- role="none": a dialog's header/footer are not the page's banner/contentinfo landmarks (two stacked dialogs would duplicate them). -->
          <header v-if="title" role="none" class="flex shrink-0 items-start justify-between gap-4 border-b border-border px-5 pb-4 pt-2 sm:px-6 sm:pt-4">
            <div class="min-w-0">
              <h2 :id="titleId" class="text-lg font-semibold tracking-tight text-foreground">{{ title }}</h2>
              <p v-if="description" :id="descriptionId" class="mt-0.5 text-sm text-muted-foreground">{{ description }}</p>
            </div>
            <UiCloseButton v-if="!hideClose" class="-me-2" data-testid="modal-close" @click="requestClose('button')" />
          </header>
          <UiCloseButton v-else-if="!hideClose" class="absolute end-3 top-3 z-10" data-testid="modal-close" @click="requestClose('button')" />
          <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain p-5 sm:p-6">
            <slot />
          </div>
          <footer v-if="$slots.footer" role="none" class="flex shrink-0 flex-wrap justify-end gap-2 border-t border-border bg-muted/30 px-5 pb-safe-3 pt-3 sm:px-6 sm:pb-3">
            <slot name="footer" />
          </footer>
          <div v-else class="shrink-0 pb-safe sm:hidden" aria-hidden="true" />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
