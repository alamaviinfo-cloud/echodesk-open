import { ref, watch } from "vue";

/**
 * True from the first time a dialog opens: `v-if` it on a `Lazy…` dialog, so its code loads on that click and the
 * dialog then stays mounted (its closing animation still plays).
 */
export function useOpenedOnce(open: () => boolean) {
  const opened = ref(open());
  watch(open, (value) => { if (value) opened.value = true; }, { flush: "sync" });
  return opened;
}
