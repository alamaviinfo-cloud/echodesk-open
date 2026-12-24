import { readonly, shallowRef, type Ref } from "vue";
import { CAM_CLASS } from "~/utils/cam";
import { isClient } from "~/utils/env";

const on = shallowRef(false);
let watching = false;

function start() {
  if (watching || !isClient || typeof document === "undefined") return;
  watching = true;
  const root = document.documentElement;
  on.value = root.classList.contains(CAM_CLASS);
  if (typeof MutationObserver === "undefined") return;
  new MutationObserver(() => (on.value = root.classList.contains(CAM_CLASS))).observe(root, { attributes: true, attributeFilter: ["class"] });
}

/**
 * Whether the glass design is drawn on this page (`html.cam`), for the shared layer primitives (`UiModal`, `UiDrawer`). They follow
 * the class: the glass panel only looks right where `cam.css` applies (not on `?embed=1` pages), and they also render outside the staff shell and in isolated tests, where there is no
 * charity context. `plugins/cam.client.ts` and the head script own the class.
 */
export function useCamLayer(): Readonly<Ref<boolean>> {
  start();
  return readonly(on);
}
