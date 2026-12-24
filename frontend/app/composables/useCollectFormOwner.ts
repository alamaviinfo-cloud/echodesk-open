import { computed, ref, shallowRef, type Ref } from "vue";
import type { AssessmentCollector } from "~/utils/assessments/queue";

/**
 * Tenant rules of the offline collect pages (`/assessments/collect`, `/orphans/visits/collect`). The queue shown is the open organization's only once its
 * collector is ready (`shown(id)` after `ready()`), never the previous one's for a moment after a switch. A form belongs
 * to the organization and device queue it was opened in (`pin()`): after a switch it stays filled (a visit is never
 * thrown away) but `elsewhere` is true and it is not sent until that organization is open again; `owns(collector)`
 * refuses any other organization's queue. `formCollector` is the pinned queue (its rounds or files feed the form).
 */
export function useCollectFormOwner<C extends object = AssessmentCollector>(collector: Ref<C | null>, formOpen: () => boolean) {
  const charity = useCharity();
  const shownFor = ref("");
  const formOf = shallowRef<{ charity: string; collector: C | null }>({ charity: "", collector: null });
  const listReady = computed(() => !!shownFor.value && shownFor.value === charity.current.value?.id);
  const elsewhere = computed(() => formOpen() && formOf.value.charity !== charity.current.value?.id);
  const formCollector = computed(() => formOf.value.collector);
  const formRounds = computed(() => (formOf.value.collector as Partial<AssessmentCollector> | null)?.rounds?.value ?? []);

  return {
    listReady,
    elsewhere,
    formCollector,
    formRounds,
    shown: (charityId: string) => void (shownFor.value = charityId),
    pin: () => void (formOf.value = { charity: shownFor.value, collector: collector.value }),
    owns: (active: C) => !elsewhere.value && active === formOf.value.collector,
  };
}
