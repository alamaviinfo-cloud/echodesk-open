import { ref, watch, type Ref } from "vue";
import type { OrphanCustomField } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";

/**
 * The organization's own orphan fields, read once per charity for a screen (the file, the list filter,
 * the import mapping). Read with `orphans.program` or `orphans.settings`; without either nothing is asked. A charity
 * switch reads them again and drops the old list at once, so one organization's fields never show in another's.
 */
export function useOrphanCustomFields(): { fields: Ref<OrphanCustomField[]>; reload: () => Promise<void> } {
  const charity = useCharity();
  const orphans = useOrphans();
  const fields = ref<OrphanCustomField[]>([]);
  let asked = 0;

  async function reload() {
    const ticket = ++asked;
    const allowed = charity.hasPermission("orphans.program") || charity.hasPermission("orphans.settings");
    if (!allowed) {
      fields.value = [];
      return;
    }
    try {
      const answer = await orphans.customFields();
      if (ticket === asked) fields.value = answer;
    } catch {
      if (ticket === asked) fields.value = []; // the screen works without them
    }
  }

  watch(
    () => charity.current.value?.id,
    () => {
      fields.value = [];
      void reload();
    },
    { immediate: true },
  );
  return { fields, reload };
}
