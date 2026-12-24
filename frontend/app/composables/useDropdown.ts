import type { InjectionKey } from "vue";

/** Lets UiDropdownItem close its parent UiDropdown after a selection. */
export const DROPDOWN_KEY: InjectionKey<{ close: () => void }> = Symbol("ui-dropdown");
