import { onBeforeUpdate, onUpdated } from "vue";
import { camFlipCapture, camFlipPlay, type CamFlipSnapshot } from "~/utils/camMotion";

/**
 * A list whose rows slide to their new places when a filter, a sort or a completed row changes it. The calling component's own re-render is the change: its rows are measured before and
 * after. `selector` picks the moving parts when they are not the container's children (never nested in each other).
 */
export function useCamFlip(container: () => Element | null | undefined, selector?: string) {
  let before: CamFlipSnapshot | null = null;
  onBeforeUpdate(() => {
    before = camFlipCapture(container(), selector);
  });
  onUpdated(() => {
    const snapshot = before;
    before = null;
    camFlipPlay(container(), snapshot, selector);
  });
}
