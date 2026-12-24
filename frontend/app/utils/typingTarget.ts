/**
 * Whether a key press belongs to something else: a field being typed in, or an open dialog (a page shortcut such as
 * Ayarlar's "/" must not move focus out of either).
 */
export function isTypingTarget(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  if (el && typeof el.tagName === "string") {
    if (el.isContentEditable || el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT") return true;
  }
  return typeof document !== "undefined" && !!document.querySelector("[role='dialog'][aria-modal='true']");
}
