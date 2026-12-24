import { onBeforeUnmount, onMounted, readonly, ref } from "vue";
import { isClient } from "~/utils/env";

const NON_TEXT_INPUTS = new Set(["checkbox", "radio", "button", "submit", "reset", "file", "range", "color", "image"]);

/** A field that brings up the on-screen keyboard when focused. */
export function opensKeyboard(el: Element | null): boolean {
  if (!el) return false;
  if (el.tagName === "TEXTAREA" || (el as HTMLElement).isContentEditable) return true;
  return el.tagName === "INPUT" && !NON_TEXT_INPUTS.has((el as HTMLInputElement).type);
}

/**
 * True while the phone's keyboard is (about to be) open: a text field has focus on a
 * touch screen. Native apps hide their tab bar then; so does the shell's.
 */
export function useSoftKeyboard() {
  const open = ref(false);
  if (!isClient) return readonly(open);
  const coarse = window.matchMedia?.("(pointer: coarse)");
  // focusout fires before the next field's focusin: read activeElement once both settled.
  const update = () => requestAnimationFrame(() => {
    open.value = !!coarse?.matches && opensKeyboard(document.activeElement);
  });
  onMounted(() => {
    document.addEventListener("focusin", update);
    document.addEventListener("focusout", update);
  });
  onBeforeUnmount(() => {
    document.removeEventListener("focusin", update);
    document.removeEventListener("focusout", update);
  });
  return readonly(open);
}
