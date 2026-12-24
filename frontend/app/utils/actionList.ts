import type { InjectionKey } from "vue";

/**
 * True inside an action sheet list (the "⋯" overflow of `UiActionBar`): `UiButton`
 * and `UiIconButton` then render as full-width list rows (icon buttons show their
 * label). Dialogs and drawers reset it, so buttons inside a dialog opened from
 * the list look normal again.
 */
export const ACTION_LIST_KEY: InjectionKey<boolean> = Symbol("action-list");

/** Row look shared by both buttons inside an action sheet. */
export const ACTION_LIST_ROW =
  "action-row relative flex h-12 w-full items-center justify-start gap-3 rounded-xl border-0 bg-transparent px-3 text-base font-medium text-foreground shadow-none hover:bg-muted active:scale-100 active:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-0";
