<script setup lang="ts">
import { computed, provide, ref } from "vue";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { useOverlay } from "~/composables/useOverlay";
import { useSheetDrag } from "~/composables/useSheetDrag";
import { ACTION_LIST_KEY } from "~/utils/actionList";
import { mediaBelow } from "~/utils/breakpoints";
import { arrowStepFor } from "~/utils/recordPanel";
import { shouldDismissCamSheet } from "~/utils/sheetDrag";

/**
 * The glass layer behind `UiDrawer` and `UiModal`, rendered only while the glass design is on. From `lg` a
 * panel floats at the side over the sheet (`side`) or a card rises at the bottom (`confirm`); below `lg` both are a
 * bottom sheet with a handle that closes on a drag past 35 % or a flick above 0.6 px/ms. Dialog plumbing (Esc, focus
 * trap and return, scroll lock) is `useOverlay`; ↑/↓ are reported as `step` only while this is the top layer.
 */
const props = withDefaults(defineProps<{
  open: boolean;
  variant?: "side" | "confirm";
  /** Desktop width of a side panel in px. */
  width?: number;
  labelledby?: string;
  describedby?: string;
  label?: string;
  layer?: "base" | "top";
  /** A swipe down: closes (`close`), asks the owner and springs back (`ask`, a dirty form), or only springs back (`off`). */
  swipe?: "close" | "ask" | "off";
  /** Report ↑/↓ as `step` (a record panel over a loaded list). */
  steppable?: boolean;
  /** A confirmation card of short text and buttons: dense glass instead of the opaque sheet (never a form). */
  glass?: boolean;
}>(), { variant: "side", width: 452, layer: "base", swipe: "close", labelledby: undefined, describedby: undefined, label: undefined });

const emit = defineEmits<{
  dismiss: [source: "backdrop" | "escape" | "swipe"];
  step: [direction: -1 | 1];
  "field-input": [event: Event];
}>();

const panel = ref<HTMLElement | null>(null);
provide(ACTION_LIST_KEY, false);
const phone = useMediaQuery(mediaBelow("lg"));

const overlay = useOverlay({ open: () => props.open, panel, onEscape: () => emit("dismiss", "escape"), keepFocusInside: true });

const drag = useSheetDrag(panel, {
  enabled: () => phone.value,
  dismissRule: shouldDismissCamSheet,
  onDismiss: () => {
    if (props.swipe === "off") return false;
    emit("dismiss", "swipe");
    return props.swipe === "close";
  },
});

// The scrim follows the finger: the further the sheet is pulled, the more of the page shows through.
const scrimStyle = computed(() => {
  const height = panel.value?.offsetHeight ?? 0;
  if (!drag.offset.value || !height) return undefined;
  return { opacity: String(Math.max(0, 1 - drag.offset.value / height)) };
});

function onKeydown(event: KeyboardEvent) {
  if (!props.steppable || !overlay.isTop()) return;
  const direction = arrowStepFor(event);
  if (!direction) return;
  event.preventDefault();
  emit("step", direction);
}

/** After the body is re-created (a step) the focused node may be gone: keep focus inside the dialog, or ↑/↓ and Tab escape it. */
function keepFocus() {
  const el = panel.value;
  if (el && !el.contains(document.activeElement)) el.focus({ preventScroll: true });
}
defineExpose({ keepFocus });
</script>

<template>
  <Teleport to="body">
    <Transition name="cam-panel" :duration="{ enter: 420, leave: 160 }">
      <div v-if="open" class="cam-panel-root fixed inset-0" :class="layer === 'top' ? 'z-[70]' : 'z-50'">
        <div class="cam-panel-scrim absolute inset-0" :style="scrimStyle" aria-hidden="true" data-testid="cam-panel-scrim" @click="emit('dismiss', 'backdrop')" />
        <div
          ref="panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="labelledby"
          :aria-describedby="describedby"
          :aria-label="labelledby ? undefined : label"
          tabindex="-1"
          class="cam-panel outline-none"
          :class="[`cam-panel--${variant}`, glass && 'cam-glass cam-glass--dense cam-panel--glass']"
          :style="[{ '--cam-panel-width': `${width}px` }, drag.style.value ?? {}]"
          data-testid="cam-panel"
          @keydown="onKeydown"
          @input="emit('field-input', $event)"
          @change="emit('field-input', $event)"
        >
          <span v-if="swipe !== 'off'" class="cam-panel-handle" aria-hidden="true" data-testid="sheet-handle" />
          <slot />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
