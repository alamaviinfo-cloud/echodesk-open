import type { Component } from "vue";

/** One ⌘K row. */
export interface PaletteEntry {
  key: string;
  label: string;
  detail: string;
  icon: Component;
  run: () => void;
}

/** "On this page" (the open page's own rows, `usePagePaletteRows`), the app's pages, then the "+" sheet's actions. */
export type PaletteSectionKey = "pages" | "actions";

export interface PaletteSection {
  key: PaletteSectionKey;
  items: PaletteEntry[];
}

/** Where each section's rows start in the flat list ↑/↓ walk through (option ids are `cmd-<index>`). */
export function sectionOffsets(sections: readonly PaletteSection[]): number[] {
  let next = 0;
  return sections.map((section) => {
    const start = next;
    next += section.items.length;
    return start;
  });
}
