import { computed, type Ref } from "vue";
import { Repeat, UserRound } from "lucide-vue-next";
import { visiblePalettePages, visiblePaletteShortcuts } from "~/utils/navigation";
import { fold } from "~/utils/fold";
import type { PaletteEntry } from "~/utils/commandPalette";
import type { SettingsPaletteRow } from "~/utils/settingsDirectory";

/**
 * ⌘K's page rows: every titled page of the registry the person may open (in the menu or not), sub-pages, the Settings
 * directory's sections, then the account page and, for a person with several organizations, the switch. Filtered by the typed text, accents folded.
 */
export function useCommandPalettePages(query: Ref<string>, settingsRows: Ref<SettingsPaletteRow[]>, go: (to: string) => void) {
  const { t } = useI18n();
  const { access } = usePageAccess();
  const { several } = useMyCharities();

  /** Extra words a page is found by (⌘K only, never shown). */
  const keywords = (key?: string) => (key ? t(key) : "");

  return computed<PaletteEntry[]>(() => {
    const pages = visiblePalettePages(access).map(({ page, areaLabelKey }) => ({
      key: page.to,
      label: t(page.labelKey),
      detail: t(areaLabelKey),
      to: page.to,
      icon: page.icon,
      words: keywords(page.keywordsKey),
    }));
    // A sub-page: the detail names the page it lives under.
    const shortcuts = visiblePaletteShortcuts(access).map(({ shortcut, item }) => ({
      key: shortcut.key,
      label: t(shortcut.labelKey),
      detail: t(item.labelKey),
      to: shortcut.to,
      icon: item.icon,
      words: keywords(shortcut.keywordsKey),
    }));
    const all = [
      ...pages,
      ...shortcuts,
      ...settingsRows.value,
      { key: "account", label: t("account.title"), detail: t("nav.groups.account"), to: "/account", icon: UserRound, words: "" },
      ...(several.value
        ? [{ key: "switch", label: t("charity.switch"), detail: t("nav.groups.account"), to: "/auth/select-charity", icon: Repeat, words: "" }]
        : []),
    ];
    const q = fold(query.value.trim());
    return all
      .filter((e) => !q || fold(`${e.label} ${e.detail} ${e.words}`).includes(q))
      .map(({ to, key, label, detail, icon }) => ({ key, label, detail, icon, run: () => go(to) }));
  });
}
