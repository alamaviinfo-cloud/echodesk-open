import { onBeforeUnmount, onMounted, ref, type Ref } from "vue";

// Layout offsets, not the on-screen box: the entering page is still moved by its fade-in transform when this runs.
function topInSheet(el: HTMLElement, sheet: HTMLElement): number | null {
  let top = 0;
  let node: HTMLElement | null = el;
  while (node && node !== sheet) {
    top += node.offsetTop;
    node = node.offsetParent as HTMLElement | null;
  }
  return node === sheet ? top : null;
}

/** How far the field behind the header reaches past its left and right edges, in px. */
export interface FieldReach { left: number; right: number }

/**
 * The field reaches the sheet's inner edges, so a header in a narrow column (`max-w-3xl`, `mx-auto
 * max-w-4xl`) still opens the whole sheet instead of leaving a white block beside the band. A side stops at the
 * column whose neighbour stands beside the header (a grid or row column), where the field would cover it; there
 * it keeps the old reach (the sheet's padding). The page's fade-in moves it only vertically, so the boxes compare.
 */
export function fieldReach(el: HTMLElement, sheet: HTMLElement, pad: number): FieldReach {
  const box = el.getBoundingClientRect();
  const sheetBox = sheet.getBoundingClientRect();
  const innerLeft = sheetBox.left + sheet.clientLeft;
  const innerRight = innerLeft + sheet.clientWidth;
  let left = innerLeft;
  let right = innerRight;
  for (let node: HTMLElement | null = el; node && node !== sheet; node = node.parentElement) {
    const own = node.getBoundingClientRect();
    for (const sibling of Array.from(node.parentElement?.children ?? [])) {
      if (sibling === node) continue;
      const other = sibling.getBoundingClientRect();
      if (other.width === 0 || other.bottom <= own.top || other.top >= own.bottom) continue;
      if (other.right <= own.left) left = Math.max(left, own.left);
      else if (other.left >= own.right) right = Math.min(right, own.right);
    }
  }
  return {
    left: left > innerLeft ? pad : Math.max(pad, box.left - innerLeft),
    right: right < innerRight ? pad : Math.max(pad, innerRight - box.right),
  };
}

/**
 * The glass design: the page header that opens the shell's sheet sits on the light field
 * above it. True only for a header at the very top of the
 * sheet (`main#main-content`, padded), so a header inside a card, a drawer or lower on a page stays on the
 * sheet. The look itself is CSS (`.cam-page-header--field`, from `lg`); this decides where it applies and how far the
 * field reaches sideways (`--cam-field-left` / `--cam-field-right` on the header, `fieldReach`).
 */
export function usePageHeaderOnField(root: Ref<HTMLElement | null>) {
  const onField = ref(false);
  let observer: ResizeObserver | null = null;
  let frame = 0;

  function check() {
    const el = root.value;
    const sheet = el?.closest<HTMLElement>("main#main-content.cam-sheet");
    if (!el || !sheet) return void (onField.value = false);
    const pad = Number.parseFloat(getComputedStyle(sheet).paddingTop) || 0;
    const top = topInSheet(el, sheet);
    onField.value = pad > 0 && top !== null && Math.abs(top - pad) < 2;
    if (!onField.value) return;
    const reach = fieldReach(el, sheet, pad);
    el.style.setProperty("--cam-field-left", `${reach.left}px`);
    el.style.setProperty("--cam-field-right", `${reach.right}px`);
  }

  onMounted(() => {
    check();
    // A block above the header that comes or goes (a skeleton, a notice that loads late) moves it without resizing
    // it, but it does resize what holds them both: look again after the first frame and whenever the header or one of
    // its ancestors inside the sheet changes size. The sheet itself too: a wider window moves a centred column
    // without resizing it, and the field must follow the sheet's edges.
    frame = requestAnimationFrame(check);
    const sheet = root.value?.closest<HTMLElement>("main#main-content.cam-sheet");
    if (!sheet || typeof ResizeObserver === "undefined") return;
    observer = new ResizeObserver(check);
    for (let node = root.value; node && node !== sheet; node = node.parentElement) observer.observe(node);
    observer.observe(sheet);
  });
  onBeforeUnmount(() => {
    cancelAnimationFrame(frame);
    observer?.disconnect();
  });

  return onField;
}
