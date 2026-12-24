import { useConfirm } from "~/composables/useConfirm";

/**
 * Tenant isolation for in-app dialogs: a confirm, prompt or choice belongs to the organization it was asked in. When
 * the active organization changes (a `?charity=` link or a push tap that keeps the page), every open request is
 * answered "no" in the same tick, so no dialog shows the old organization's record under the new one and no caller
 * acts on an answer given after the switch.
 */
export default defineNuxtPlugin({
  name: "confirm-tenant",
  setup() {
    const charity = useCharity();
    const { cancelAll } = useConfirm();
    watch(() => charity.current.value?.id, (now, before) => {
      if (before && now !== before) cancelAll();
    }, { flush: "sync" });
  },
});
