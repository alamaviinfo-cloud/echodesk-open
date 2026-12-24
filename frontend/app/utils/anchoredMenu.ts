/**
 * Where a menu opened from a button stands (the wide-screen "⋯" of `UiActionSheet`):
 * under the button with its inline-end edge on the button's, above it when there is no room below, always on screen.
 * `transformOrigin` is the button's centre in the menu's own box, so the menu grows out of the button it came from.
 */
export interface MenuViewport {
  width: number;
  height: number;
  rtl?: boolean;
}

const GAP = 8;

export function placeAnchoredMenu(anchor: Pick<DOMRect, "left" | "right" | "top" | "bottom">, menuWidth: number, menuHeight: number, viewport: MenuViewport): Record<string, string> {
  const maxLeft = Math.max(GAP, viewport.width - GAP - menuWidth);
  const left = Math.min(Math.max(GAP, viewport.rtl ? anchor.left : anchor.right - menuWidth), maxLeft);
  const below = anchor.bottom + GAP;
  const up = below + menuHeight > viewport.height - GAP && anchor.top - GAP - menuHeight >= GAP;
  const top = up ? anchor.top - GAP - menuHeight : below;
  const originX = (anchor.left + anchor.right) / 2 - left;
  const originY = (anchor.top + anchor.bottom) / 2 - top;
  return { left: `${Math.round(left)}px`, top: `${Math.round(top)}px`, transformOrigin: `${Math.round(originX)}px ${Math.round(originY)}px` };
}
