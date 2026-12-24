import { computed, shallowRef, watch, type Ref } from "vue";

interface Entry {
  client_uuid: string;
  status: string;
}
interface Queue {
  entries: Ref<Entry[]>;
}

/**
 * What the end screen of a phone form says about the form just sent: still waiting on this device, or gone to the
 * server. It follows the queue the form went into, so the words change by themselves when the network comes back.
 * `onRefused`: the server refused it only then; the page shows its list, where the entry says why.
 */
export function useSentForm(onRefused: () => void) {
  const sent = shallowRef<{ queue: Queue; id: string } | null>(null);
  const entry = computed(() => sent.value?.queue.entries.value.find((e) => e.client_uuid === sent.value?.id));
  watch(() => entry.value?.status, (status) => {
    if (status === "failed") onRefused();
  });
  return {
    waiting: computed(() => !!entry.value),
    follow: (queue: Queue, id: string) => void (sent.value = { queue, id }),
  };
}
