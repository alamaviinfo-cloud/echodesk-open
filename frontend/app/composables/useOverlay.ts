import { nextTick, onBeforeUnmount, watch, type Ref } from "vue";

const FOCUSABLE = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled]):not([type='hidden'])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
  "[contenteditable='true']",
].join(",");

/** Sent on `window` when a dialog, drawer or panel opens: open menus close, so two layers never stand together. */
export const OVERLAY_OPENED_EVENT = "ui:overlay-opened";

/** Open overlays, innermost last: only the top one reacts to Esc and Tab. */
const stack: symbol[] = [];
let scrollLocks = 0;
let savedOverflow = "";

function lockScroll() {
  if (scrollLocks++ === 0) {
    savedOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
  }
}

function unlockScroll() {
  if (scrollLocks > 0 && --scrollLocks === 0) document.body.style.overflow = savedOverflow;
}

function focusables(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
    (el) => !el.hasAttribute("inert") && el.getClientRects().length > 0,
  );
}

export interface OverlayOptions {
  open: Ref<boolean> | (() => boolean);
  panel: Ref<HTMLElement | null>;
  /** Called for Esc; the owner decides whether to actually close (e.g. dirty forms). */
  onEscape: () => void;
  lockScroll?: boolean;
  /**
   * When the preferred field cannot take focus (a hidden file input), focus the panel itself instead of leaving it on
   * the page behind (the glass panel: ↑/↓ and Esc must reach it). Off for today's dialogs, which keep their behaviour.
   */
  keepFocusInside?: boolean;
}

/**
 * Dialog plumbing shared by UiModal, UiDrawer and the mobile nav: Esc to close,
 * Tab stays inside the panel, page scroll is locked, and focus returns to the
 * element that opened the overlay once it closes.
 */
export function useOverlay(options: OverlayOptions) {
  const id = Symbol("overlay");
  let opener: HTMLElement | null = null;
  let active = false;

  function isTop() {
    return stack[stack.length - 1] === id;
  }

  function onKeydown(event: KeyboardEvent) {
    if (!active || !isTop()) return;
    if (event.key === "Escape") {
      // Something inside cancels first (an open menu or '@' picker, a message being edited); the next Esc closes.
      if ((event.target as Element | null)?.closest?.("[data-escape-owner]")) return;
      event.stopPropagation();
      options.onEscape();
      return;
    }
    if (event.key !== "Tab" || !options.panel.value) return;
    const items = focusables(options.panel.value);
    if (items.length === 0) {
      event.preventDefault();
      options.panel.value.focus();
      return;
    }
    const first = items[0]!;
    const last = items[items.length - 1]!;
    const current = document.activeElement;
    if (event.shiftKey && (current === first || !options.panel.value.contains(current))) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && current === last) {
      event.preventDefault();
      first.focus();
    }
  }

  async function activate() {
    if (active || typeof document === "undefined") return;
    active = true;
    stack.push(id);
    opener = document.activeElement as HTMLElement | null;
    if (options.lockScroll !== false) lockScroll();
    document.addEventListener("keydown", onKeydown, true);
    window.dispatchEvent(new Event(OVERLAY_OPENED_EVENT));
    await nextTick();
    const panel = options.panel.value;
    if (!panel || panel.contains(document.activeElement)) return;
    const preferred = panel.querySelector<HTMLElement>("[autofocus], [data-autofocus]");
    const firstField = panel.querySelector<HTMLElement>(
      "input:not([type='hidden']):not([disabled]), textarea:not([disabled]), select:not([disabled])",
    );
    (preferred ?? firstField ?? panel).focus({ preventScroll: true });
    if (options.keepFocusInside && !panel.contains(document.activeElement)) panel.focus({ preventScroll: true });
  }

  function deactivate() {
    if (!active) return;
    active = false;
    const index = stack.indexOf(id);
    if (index >= 0) stack.splice(index, 1);
    if (options.lockScroll !== false) unlockScroll();
    document.removeEventListener("keydown", onKeydown, true);
    if (opener && document.contains(opener)) opener.focus({ preventScroll: true });
    opener = null;
  }

  const source = typeof options.open === "function" ? options.open : () => (options.open as Ref<boolean>).value;
  watch(source, (open) => (open ? activate() : deactivate()), { immediate: true });
  onBeforeUnmount(deactivate);

  return { isTop };
}
