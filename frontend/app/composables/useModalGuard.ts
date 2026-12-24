import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useConfirm } from "~/composables/useConfirm";
import { registerDirtyGuard } from "~/composables/useUnsavedGuard";

export type ModalCloseSource = "backdrop" | "escape" | "button" | "swipe";

interface ModalGuardProps {
  open: boolean;
  persistent?: boolean;
  dirty?: boolean;
  guard?: boolean;
}

/**
 * `UiModal`'s unsaved-work guard (split out of Modal.vue, behaviour unchanged): typing inside counts as unsaved
 * unless it is a search field or inside `[data-dirty-ignore]`; a dirty modal asks "discard?" before it closes, warns
 * on page unload and joins the pull-to-refresh registry. A persistent modal ignores backdrop clicks.
 */
export function useModalGuard(props: ModalGuardProps, close: () => void) {
  const { t } = useI18n();
  const { confirm } = useConfirm();
  const touched = ref(false);
  let closing = false;

  watch(() => props.open, (open) => {
    if (open) touched.value = false;
  });
  watch(() => props.dirty, (dirty, prev) => {
    if (prev === true && dirty === false) touched.value = false;
  });

  function onPanelInput(event: Event) {
    const el = event.target as HTMLInputElement | null;
    if (!props.guard || !el || el.type === "search" || el.closest("[data-dirty-ignore]")) return;
    touched.value = true;
  }

  const isDirty = computed(() => !!props.dirty || (!!props.guard && touched.value));

  // Browser unload warning + pull-to-refresh registry only (no in-app route-leave confirm across ~180 modals).
  function onBeforeUnload(event: BeforeUnloadEvent) {
    if (!props.open || !isDirty.value) return;
    event.preventDefault();
    event.returnValue = "";
  }

  if (typeof window !== "undefined") {
    watch(
      () => props.open && isDirty.value,
      (active) => {
        if (active) window.addEventListener("beforeunload", onBeforeUnload);
        else window.removeEventListener("beforeunload", onBeforeUnload);
      },
      { immediate: true },
    );
    onBeforeUnmount(() => window.removeEventListener("beforeunload", onBeforeUnload));
  }

  const unregisterDirtyGuard = registerDirtyGuard(() => props.open && isDirty.value);
  onBeforeUnmount(unregisterDirtyGuard);

  async function requestClose(source: ModalCloseSource) {
    if (closing) return;
    if (source === "backdrop" && props.persistent) return;
    if (isDirty.value) {
      closing = true;
      const discard = await confirm({
        title: t("common.discardTitle"),
        message: t("common.discardMessage"),
        confirmText: t("common.discard"),
        cancelText: t("common.keepEditing"),
        danger: true,
      });
      closing = false;
      if (!discard) return;
    }
    close();
  }

  return { isDirty, onPanelInput, requestClose };
}
