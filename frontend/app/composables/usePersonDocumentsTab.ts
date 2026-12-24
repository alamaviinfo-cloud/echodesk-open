import { computed } from "vue";
import { FileText } from "lucide-vue-next";
import type { TabItem } from "~/components/ui/Tabs.vue";
import { canSeeDocuments, PEOPLE_KINDS, type PeopleKindKey } from "~/utils/peopleKinds";

/**
 * The card's documents tab, built the same way for every people kind that has documents (key `documents`): the tab
 * exists only when the kind has documents and the caller holds one of the kind's document permissions. The panel
 * is the kind's own document list; every file opens through `PrivateFileLink`.
 */
export function usePersonDocumentsTab(kind: PeopleKindKey) {
  const { t } = useI18n();
  const charity = useCharity();
  const visible = computed(() => canSeeDocuments(PEOPLE_KINDS[kind], (codename) => charity.hasPermission(codename)));
  const tab = computed<TabItem | null>(() => (visible.value ? { key: "documents", label: t("people.card.documents"), icon: FileText } : null));
  return { visible, tab };
}
