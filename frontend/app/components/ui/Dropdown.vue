<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, provide, ref, useId } from "vue";
import { cn } from "~/utils/cn";
import { DROPDOWN_KEY } from "~/composables/useDropdown";
import { useCamLayer } from "~/composables/useCamLayer";
import { OVERLAY_OPENED_EVENT } from "~/composables/useOverlay";
import { menuEdgeShift } from "~/utils/menuEdge";

const props = withDefaults(
  defineProps<{
    align?: "left" | "right";
    /** Tailwind width class for the menu panel. */
    widthClass?: string;
    /** Long menus scroll inside this height instead of running off-screen. */
    maxHeightClass?: string;
    /**
     * Render the menu on <body> with fixed positioning, for triggers inside
     * scrolling or overflow-hidden containers (kanban columns, tables).
     */
    teleport?: boolean;
    /**
     * A small form instead of a list of choices (a range's two boxes, "More" filters): `role="dialog"` named by
     * `label`, the arrow keys left to its fields, the first field focused on opening. Esc still closes it.
     */
    panel?: boolean;
    label?: string;
    class?: string;
  }>(),
  { align: "right", widthClass: "w-56", maxHeightClass: "max-h-[min(70vh,24rem)]" },
);
/** The menu opened (by click or keyboard): what it shows can be refreshed. */
const emit = defineEmits<{ open: [] }>();

const open = ref(false);
const root = ref<HTMLElement | null>(null);
const menu = ref<HTMLElement | null>(null);
const menuId = useId();
/** Opens upward when there isn't room below the trigger. */
const flipUp = ref(false);
const fixedStyle = ref<Record<string, string>>({});
/** The glass design only: the sideways shift (px) that keeps the open menu on screen (a right-aligned "⋯" near a phone's left edge). */
const edgeShift = ref(0);
const triggerAttrs = computed(() => ({
  "aria-haspopup": (props.panel ? "dialog" : "menu") as "dialog" | "menu",
  "aria-expanded": open.value,
  "aria-controls": menuId,
}));

const FOCUSABLE = "input:not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled]), [tabindex]:not([tabindex='-1'])";

function items(): HTMLElement[] {
  if (props.panel) return Array.from(menu.value?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []);
  return Array.from(menu.value?.querySelectorAll<HTMLElement>("[role^=menuitem]:not([disabled])") ?? []);
}

function trigger(): HTMLElement | null {
  return root.value?.querySelector<HTMLElement>("[aria-haspopup]") ?? root.value;
}

/** Decide up/down and, when teleported, pin the menu next to the trigger. */
function place() {
  const anchor = trigger();
  const panel = menu.value;
  if (!anchor || !panel) return;
  const rect = anchor.getBoundingClientRect();
  const height = panel.offsetHeight;
  const gap = 8;
  flipUp.value = rect.bottom + gap + height > window.innerHeight && rect.top - gap - height > 0;
  edgeShift.value = cam.value ? camEdgeShift(rect, panel.offsetWidth) : 0;
  if (!props.teleport) return;
  const style: Record<string, string> = { position: "fixed" };
  style.top = flipUp.value ? `${Math.max(gap, rect.top - gap - height)}px` : `${rect.bottom + gap}px`;
  if (props.align === "right") style.right = `${Math.max(gap, window.innerWidth - rect.right)}px`;
  else style.left = `${Math.max(gap, rect.left)}px`;
  fixedStyle.value = style;
}

/** The menu's left edge as laid out (before the opening scale), measured from the trigger, not the animating box. */
function camEdgeShift(rect: DOMRect, width: number): number {
  // Teleported: mirror the clamp `place()` already put in `fixedStyle`, so the menu is not moved twice.
  const end = props.teleport ? Math.min(rect.right, window.innerWidth - 8) : root.value?.getBoundingClientRect().right ?? rect.right;
  const start = props.teleport ? Math.max(rect.left, 8) : root.value?.getBoundingClientRect().left ?? rect.left;
  return menuEdgeShift(props.align === "right" ? end - width : start, width, window.innerWidth);
}

async function show(focusFirst = false) {
  open.value = true;
  emit("open");
  document.addEventListener("pointerdown", onOutside, true);
  window.addEventListener("resize", place);
  window.addEventListener("scroll", place, true);
  window.addEventListener(OVERLAY_OPENED_EVENT, onOverlayOpened);
  await nextTick();
  place();
  if (focusFirst || props.panel) items()[0]?.focus();
}

function detach() {
  document.removeEventListener("pointerdown", onOutside, true);
  window.removeEventListener("resize", place);
  window.removeEventListener("scroll", place, true);
  window.removeEventListener(OVERLAY_OPENED_EVENT, onOverlayOpened);
}
/** A dialog opened (from this menu or a button beside it): the menu must not stay open above or under it. */
function onOverlayOpened() {
  close();
}

function close(returnFocus = false) {
  if (!open.value) return;
  // A panel's text box reports on `change`: blur it first, so what was typed is kept when the panel closes.
  const focused = document.activeElement as HTMLElement | null;
  if (props.panel && focused && menu.value?.contains(focused)) focused.blur();
  open.value = false;
  detach();
  if (returnFocus) trigger()?.focus();
}

function toggle() {
  if (open.value) close();
  else void show();
}

function onOutside(event: PointerEvent) {
  const target = event.target as Node;
  if (root.value?.contains(target) || menu.value?.contains(target)) return;
  close();
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === "Escape" && open.value) {
    event.stopPropagation();
    close(true);
    return;
  }
  if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
  // A panel's fields (a select box) own the arrow keys.
  if (props.panel && open.value) return;
  event.preventDefault();
  if (!open.value) {
    void show(true);
    return;
  }
  const list = items();
  const index = list.indexOf(document.activeElement as HTMLElement);
  const next = event.key === "ArrowDown" ? (index + 1) % list.length : (index - 1 + list.length) % list.length;
  list[next]?.focus();
}

provide(DROPDOWN_KEY, { close: () => close(true) });
// Dense glass, opened from the trigger's corner. Keyboard unchanged.
const cam = useCamLayer();
const enterFrom = computed(() => {
  if (cam.value) return "opacity-0 scale-[0.96]";
  return flipUp.value ? "opacity-0 translate-y-1 scale-[0.98]" : "opacity-0 -translate-y-1 scale-[0.98]";
});
const camOrigin = computed(() => `${flipUp.value ? "bottom" : "top"} ${props.align === "right" ? "right" : "left"}`);
onBeforeUnmount(detach);
</script>

<template>
  <!-- While open, Esc is the menu's: an enclosing drawer or modal closes only on the next one. -->
  <div ref="root" :class="cn('relative inline-block', props.class)" :data-escape-owner="open ? '' : undefined" @keydown="onKeydown">
    <slot name="trigger" :open="open" :toggle="toggle" :menu-id="menuId" :attrs="triggerAttrs" />
    <Teleport to="body" :disabled="!teleport">
      <Transition
        enter-active-class="transition duration-150 ease-out"
        :enter-from-class="enterFrom"
        leave-active-class="transition duration-100 ease-in"
        leave-to-class="opacity-0 scale-[0.98]"
      >
        <div
          v-if="open"
          :id="menuId"
          ref="menu"
          :role="panel ? 'dialog' : 'menu'"
          :aria-label="label"
          data-escape-owner=""
          :style="cam ? { ...(teleport ? fixedStyle : {}), transformOrigin: camOrigin, ...(edgeShift ? { '--cam-menu-shift': `${edgeShift}px` } : {}) } : teleport ? fixedStyle : undefined"
          :class="cn(
            'custom-scrollbar z-[60] overflow-y-auto rounded-xl border border-border bg-surface-raised p-1.5 shadow-lg shadow-slate-900/10',
            teleport ? '' : ['absolute', flipUp ? 'bottom-full mb-2 origin-bottom' : 'top-full mt-2 origin-top', align === 'right' ? 'right-0' : 'left-0'],
            widthClass,
            maxHeightClass,
            cam && 'cam-glass cam-glass--dense cam-menu',
          )"
          @keydown="teleport && onKeydown($event)"
        >
          <slot :close="close" />
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
