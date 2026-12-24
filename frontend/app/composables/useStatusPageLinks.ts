import { computed } from "vue";
import { visiblePalettePages } from "~/utils/navigation";
import type { StatusPageLink } from "~/utils/statusPage";

/**
 * The pages the 404 sheet may offer (search and suggestions): exactly ⌘K's titled pages, so only pages the person may
 * open. Empty before the organization and its permissions are known (signed out, a failed boot): the sheet then shows
 * only the way home.
 */
export function useStatusPageLinks() {
  const { t } = useI18n();
  const charity = useCharity();
  const { access } = usePageAccess();

  return computed<StatusPageLink[]>(() => {
    if (!charity.permissions.value) return [];
    return visiblePalettePages(access).map(({ page }) => ({
      to: page.to,
      label: t(page.labelKey),
      words: page.keywordsKey ? t(page.keywordsKey) : "",
    }));
  });
}
