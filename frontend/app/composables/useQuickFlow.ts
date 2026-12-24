import { computed, onBeforeUnmount, onMounted, reactive, ref, watch, type UnwrapNestedRefs } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { clearAllQuickFlows, clearQuickFlow, readQuickFlow, writeQuickFlow } from "~/utils/quickFlowStore";

export interface QuickFlowOptions<S extends object, K extends string> {
  /** sessionStorage key of this flow ("distribution"…). */
  key: string;
  steps: readonly K[];
  initial: () => S;
  /** Unsaved work worth a "discard?" question; default: past the first step and not on the last. */
  isDirty?: (state: UnwrapNestedRefs<S>, step: K) => boolean;
}

/**
 * Step state of a quick field flow (`/quick/*`): one decision per step, the
 * answers kept in sessionStorage so a brief trip to another app doesn't lose
 * them, and an in-app "discard?" question before leaving with unsaved work.
 */
export function useQuickFlow<S extends object, K extends string>(options: QuickFlowOptions<S, K>) {
  const { t } = useI18n();
  const dialog = useConfirm();
  const { steps } = options;
  const first = steps[0]!;
  const last = steps[steps.length - 1]!;

  const charity = useCharity();
  // A finished flow (on its last step) starts fresh next time instead of showing "done" again; answers typed in
  // another organization never come back (tenant).
  const snapshot = readQuickFlow<S, K>(options.key, Date.now(), charity.current.value?.id ?? "");
  const saved = snapshot && snapshot.step !== last && steps.includes(snapshot.step) ? snapshot : null;
  const state = reactive({ ...options.initial(), ...(saved?.state ?? {}) }) as UnwrapNestedRefs<S>;
  const step = ref<K>(saved ? saved.step : first);
  /** The flow continued where the person left it (after a reload). */
  const restored = !!saved && step.value !== first;
  const index = computed(() => steps.indexOf(step.value));
  let leaving = false;

  const dirty = computed(() =>
    options.isDirty ? options.isDirty(state, step.value) : index.value > 0 && step.value !== last,
  );

  function goTo(next: K) {
    step.value = next;
  }
  function next() {
    const following = steps[index.value + 1];
    if (following) step.value = following;
  }
  function back() {
    const previous = steps[index.value - 1];
    if (previous) step.value = previous;
  }
  /** Starts over; `keep` carries answers into the new round. */
  function reset(keep: Partial<S> = {}) {
    Object.assign(state, options.initial(), keep);
    step.value = first;
  }
  /** Leaves on purpose (Bitir, hand-off to another flow): no "discard?" question. */
  function allowLeave(clearSaved = true) {
    leaving = true;
    if (clearSaved) clearQuickFlow(options.key);
  }

  watch([step, () => state], () => writeQuickFlow(options.key, step.value, state, Date.now(), charity.current.value?.id ?? ""), { deep: true });

  // Tenant: the answers belong to the organization they were typed in. A switch while the flow is open
  // starts it over in the same tick (no person, household or aid of the other organization stays on screen or is sent)
  // and forgets every quick flow's saved answers.
  watch(() => charity.current.value?.id, (id, before) => {
    if (!before || id === before) return;
    reset();
    clearAllQuickFlows();
  }, { flush: "sync" });

  // Back after a reload (the phone dropped the page while the camera was open): say so, offer a clean start.
  onMounted(() => {
    if (!restored) return;
    useToast().info(t("quick.resumed"), { action: { label: t("quick.startOver"), handler: () => reset() } });
  });

  function onBeforeUnload(event: BeforeUnloadEvent) {
    if (!dirty.value || leaving) return;
    event.preventDefault();
    event.returnValue = "";
  }
  if (typeof window !== "undefined") {
    window.addEventListener("beforeunload", onBeforeUnload);
    onBeforeUnmount(() => window.removeEventListener("beforeunload", onBeforeUnload));
  }

  try {
    onBeforeRouteLeave(async () => {
      if (leaving || !dirty.value) return true;
      const discard = await dialog.confirm({
        title: t("quick.leaveTitle"),
        message: t("quick.leaveMessage"),
        confirmText: t("quick.leaveConfirm"),
        cancelText: t("quick.leaveCancel"),
        danger: true,
      });
      if (discard) clearQuickFlow(options.key);
      return discard;
    });
  } catch {
    // Outside a router view (unit tests): only the unload prompt applies.
  }

  return { state, step, index, steps, dirty, restored, goTo, next, back, reset, allowLeave };
}

