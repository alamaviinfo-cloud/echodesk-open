<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, provide, ref, useId, watch } from "vue";
import UiCloseButton from "~/components/ui/CloseButton.vue";
import { useCamLayer } from "~/composables/useCamLayer";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { useOverlay } from "~/composables/useOverlay";
import { useSheetDrag } from "~/composables/useSheetDrag";
import { ACTION_LIST_KEY } from "~/utils/actionList";
import { mediaBelow } from "~/utils/breakpoints";
import { placeAnchoredMenu } from "~/utils/anchoredMenu";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title?: string;
    /** Accessible name when there is no title. */
    label?: string;
    /** The content is action buttons: render them as list rows and close after a pick. */
    list?: boolean;
    /** Keep the content mounted while closed (actions whose own dialogs live inside them). */
    keepMounted?: boolean;
    /**
     * From `md`, open as a menu beside this element (the "⋯" that opened it) instead of a bottom sheet: no scrim, no
     * grabber, and it grows out of the button. Phones keep the sheet.
     */
    anchor?: HTMLElement | null;
  }>(),
  { list: false, keepMounted: false },
);

const emit = defineEmits<{ close: [] }>();

const panel = ref<HTMLElement | null>(null);
const content = ref<HTMLElement | null>(null);
const titleId = useId();
provide(ACTION_LIST_KEY, props.list);

const compact = useMediaQuery(mediaBelow("md"));
const asMenu = computed(() => !!props.anchor && !compact.value);
const menuStyle = ref<Record<string, string>>({});
/** Beside the button, on screen, and growing out of the button's centre (measured once the menu is laid out). */
function placeMenu() {
  if (!asMenu.value || !props.anchor || !panel.value) return;
  menuStyle.value = placeAnchoredMenu(props.anchor.getBoundingClientRect(), panel.value.offsetWidth, panel.value.offsetHeight, {
    width: window.innerWidth,
    height: window.innerHeight,
    rtl: getComputedStyle(props.anchor).direction === "rtl",
  });
}
function onResize() {
  if (props.open && asMenu.value) emit("close");
}
// A tick after the DOM update: `v-show` has shown the menu by then, so it has a size (its opening scale does not
// change its box), and the place is set before the first painted frame.
watch(() => props.open && asMenu.value, (on) => {
  if (typeof window === "undefined") return;
  if (on) {
    void nextTick(placeMenu);
    window.addEventListener("resize", onResize);
  } else window.removeEventListener("resize", onResize);
}, { flush: "post" });
onBeforeUnmount(() => typeof window !== "undefined" && window.removeEventListener("resize", onResize));

useOverlay({ open: () => props.open, panel, onEscape: () => emit("close") });
const drag = useSheetDrag(panel, {
  enabled: () => !asMenu.value,
  onDismiss: () => {
    emit("close");
    return true;
  },
});
watch(() => props.open, (open) => open && drag.reset());

// Picking an action closes the sheet; a dialog the action opens appears on its own.
function onContentClick(event: MouseEvent) {
  if (props.list && (event.target as Element | null)?.closest("button:not([disabled]), a[href]")) emit("close");
}

/** Whether anything is pickable (actions may hide themselves, e.g. without permission). */
const hasContent = ref(false);
let observer: MutationObserver | null = null;
function check() {
  hasContent.value = !!content.value?.querySelector("button, a[href]");
}
watch(content, (el) => {
  observer?.disconnect();
  if (el && typeof MutationObserver !== "undefined") {
    observer = new MutationObserver(check);
    observer.observe(el, { childList: true, subtree: true });
  }
  check();
}, { immediate: true, flush: "post" });
onBeforeUnmount(() => observer?.disconnect());

defineExpose({ hasContent });
// A floating dense-glass sheet that stops above the phone tab bar.
const cam = useCamLayer();
</script>

<template>
  <Teleport to="body">
    <Transition :name="asMenu ? 'action-menu' : 'sheet'" :duration="asMenu ? { enter: 420, leave: 100 } : cam ? { enter: 420, leave: 160 } : { enter: 250, leave: 150 }">
      <div v-if="keepMounted || open" v-show="open" class="fixed inset-0 z-50" :class="!asMenu && 'flex items-end justify-center'" data-testid="action-sheet" :data-menu="asMenu ? '' : undefined">
        <div class="sheet-backdrop absolute inset-0" :class="asMenu ? '' : cam ? 'cam-panel-scrim' : 'bg-slate-900/40'" aria-hidden="true" @click="emit('close')" />
        <div
          ref="panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="title && !asMenu ? titleId : undefined"
          :aria-label="title && !asMenu ? undefined : label ?? title"
          tabindex="-1"
          class="sheet-panel flex flex-col bg-surface-raised text-card-foreground outline-none"
          :class="[
            asMenu
              ? 'action-menu-panel fixed'
              : 'relative max-h-[92dvh] w-full max-w-lg rounded-t-3xl shadow-2xl shadow-slate-900/20 pb-safe-3 sm:mb-4 sm:rounded-3xl',
            cam && (asMenu ? 'cam-glass cam-glass--dense cam-action-menu' : 'cam-glass cam-glass--dense cam-action-sheet'),
          ]"
          :style="asMenu ? menuStyle : drag.style.value"
        >
          <div v-if="!asMenu" class="flex shrink-0 justify-center pb-1 pt-2.5" aria-hidden="true">
            <span class="h-1.5 w-10 rounded-full bg-control-track" />
          </div>
          <!-- role="none": a dialog's header/footer are not the page's banner/contentinfo landmarks (two stacked dialogs would duplicate them). -->
          <header v-if="title && !asMenu" role="none" class="flex shrink-0 items-center justify-between gap-3 pb-1 ps-5 pe-3">
            <h2 :id="titleId" class="min-w-0 truncate text-base font-semibold text-foreground">{{ title }}</h2>
            <UiCloseButton data-testid="sheet-close" @click="emit('close')" />
          </header>
          <div ref="content" class="custom-scrollbar min-h-0 flex-1 overflow-y-auto overscroll-contain" :class="asMenu ? 'px-1.5' : 'px-3 pb-1'" @click="onContentClick">
            <slot />
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
