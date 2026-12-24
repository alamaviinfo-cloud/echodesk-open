/** Open state of the ⌘K / Ctrl+K command palette, shared by header and layout. */
export function useCommandPalette() {
  const open = useState("command-palette:open", () => false);
  return {
    open,
    show: () => (open.value = true),
    hide: () => (open.value = false),
  };
}
