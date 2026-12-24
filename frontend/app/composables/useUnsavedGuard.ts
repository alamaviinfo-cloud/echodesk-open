import { onActivated, onBeforeUnmount, onDeactivated, watch, type Ref } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { useConfirm } from "~/composables/useConfirm";
import { isClient } from "~/utils/env";

const dirtyChecks = new Set<() => boolean>();

/** Register a dirty-state predicate so pull-to-refresh can confirm before remounting (nothing on the server). */
export function registerDirtyGuard(check: () => boolean): () => void {
  if (!isClient) return () => {};
  dirtyChecks.add(check);
  return () => dirtyChecks.delete(check);
}

/** True when any mounted guarded form or modal currently has unsaved changes. */
export function hasDirtyForms(): boolean {
  for (const check of dirtyChecks) {
    try {
      if (check()) return true;
    } catch {
      // Ignore a component tearing down.
    }
  }
  return false;
}

/**
 * Warns before unsaved work is lost: the browser's own prompt on tab close or
 * reload, and an in-app confirm on in-app navigation. Pass a ref/getter that is
 * true while there is something unsaved.
 */
export function useUnsavedGuard(dirty: Ref<boolean> | (() => boolean)) {
  const isDirty = typeof dirty === "function" ? dirty : () => dirty.value;
  const { t } = useI18n();
  const { confirm } = useConfirm();

  let unregister: (() => void) | null = registerDirtyGuard(isDirty);
  const attach = () => {
    if (!unregister) unregister = registerDirtyGuard(isDirty);
  };
  const detach = () => {
    unregister?.();
    unregister = null;
  };
  onActivated(attach);
  onDeactivated(detach);
  onBeforeUnmount(detach);

  function onBeforeUnload(event: BeforeUnloadEvent) {
    if (!isDirty()) return;
    event.preventDefault();
    // Legacy browsers need a returnValue to show the prompt.
    event.returnValue = "";
  }

  if (typeof window !== "undefined") {
    watch(
      isDirty,
      (value) => {
        if (value) window.addEventListener("beforeunload", onBeforeUnload);
        else window.removeEventListener("beforeunload", onBeforeUnload);
      },
      { immediate: true },
    );
    onBeforeUnmount(() => window.removeEventListener("beforeunload", onBeforeUnload));
  }

  // A second leave while the question is open (a back press, another link) waits for the same answer: one dialog.
  let asking: Promise<boolean> | null = null;
  try {
    onBeforeRouteLeave(() => {
      if (!isDirty()) return true;
      asking ??= confirm({
        title: t("common.discardTitle"),
        message: t("common.unsavedLeave"),
        confirmText: t("common.discard"),
        cancelText: t("common.keepEditing"),
        danger: true,
      }).finally(() => (asking = null));
      return asking;
    });
  } catch {
    // Not rendered inside a router view (e.g. unit tests); the unload guard still applies.
  }
}
