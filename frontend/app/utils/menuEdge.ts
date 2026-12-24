/**
 * How far (px) a menu box `[left, left + width]` must move sideways to stay `gap` px inside a viewport `viewport` px
 * wide: positive moves it right, negative left, 0 when it already fits. A menu wider than the room keeps its start
 * edge on screen (left in LTR terms). Used by the glass menu (`UiDropdown`) so a right-aligned "⋯" near the left edge
 * of a phone opens on screen.
 */
export function menuEdgeShift(left: number, width: number, viewport: number, gap = 8): number {
  if (left < gap) return gap - left;
  const over = left + width - (viewport - gap);
  if (over <= 0) return 0;
  return -Math.min(over, left - gap);
}
