import { onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, shallowRef } from "vue";
import { hasDirtyForms } from "~/composables/useUnsavedGuard";

type RefreshHandler = () => unknown;

function translate(key: string): string {
  try {
    const i18n = useNuxtApp().$i18n as { t?: (k: string) => unknown } | undefined;
    if (typeof i18n?.t === "function") return String(i18n.t(key));
  } catch {
    // Outside a Nuxt app (unit tests).
  }
  return key;
}

// Client-only registry (pages register on mount), so module state is safe here.
const handlers = shallowRef<Set<RefreshHandler>>(new Set());
/** Bumped to remount the current page when it registered no handler of its own. */
const remountKey = ref(0);
const refreshing = ref(false);

/** Shortest spinner time, so a fast refresh still reads as "done" rather than a flicker. */
const MIN_SPIN_MS = 500;

function setHandler(handler: RefreshHandler, on: boolean) {
  const next = new Set(handlers.value);
  if (on) next.add(handler);
  else next.delete(handler);
  handlers.value = next;
}

/**
 * Runs the page refresh (pull-to-refresh in the app shell): the handlers the
 * visible page registered with `usePageRefresh`, or else a remount of the page,
 * which reloads its data the same way a visit does.
 */
export async function runPageRefresh(): Promise<void> {
  if (refreshing.value) return;
  // Only ask when pull-to-refresh will remount the page and destroy form state;
  // pages with their own refresh handler keep their in-memory forms intact.
  const willRemount = handlers.value.size === 0;
  if (willRemount && hasDirtyForms() && typeof useConfirm === "function") {
    const discard = await useConfirm().confirm({
      title: translate("common.discardTitle"),
      message: translate("common.unsavedLeave"),
      confirmText: translate("common.discard"),
      cancelText: translate("common.keepEditing"),
      danger: true,
    });
    if (!discard) return;
  }
  refreshing.value = true;
  const started = Date.now();
  try {
    if (handlers.value.size) await Promise.allSettled([...handlers.value].map((handler) => handler()));
    else remountKey.value += 1;
  } finally {
    const left = MIN_SPIN_MS - (Date.now() - started);
    if (left > 0) await new Promise((resolve) => setTimeout(resolve, left));
    refreshing.value = false;
  }
}

/** Shell side: the key that remounts the page, and whether a refresh runs. */
export function usePageRefreshState() {
  return { remountKey, refreshing, run: runPageRefresh };
}

/**
 * Page side: `usePageRefresh(load)` makes pull-to-refresh call `load` (keeping the
 * page and its state) instead of remounting the page. Kept-alive tabs only take
 * part while they are visible.
 */
export function usePageRefresh(handler: RefreshHandler) {
  onMounted(() => setHandler(handler, true));
  onActivated(() => setHandler(handler, true));
  onDeactivated(() => setHandler(handler, false));
  onBeforeUnmount(() => setHandler(handler, false));
  return { refreshing };
}
