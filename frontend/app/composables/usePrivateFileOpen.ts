import { computed, ref, toValue, watch, type MaybeRefOrGetter } from "vue";
import { isLinkFresh, noteLinkSeen } from "~/utils/privateFiles";
import { isClient } from "~/utils/env";

export interface PrivateFileSource {
  /** The link the record came with (a per-viewer `/private-files/…` link, or public media). */
  href: MaybeRefOrGetter<string>;
  /** Asks the server again for this record and answers its fresh link ("" / null: no longer available). */
  refresh?: () => Promise<string | null | undefined>;
}

/**
 * Opening a private file: its link opens as it is while fresh; an older one is replaced by a fresh link first (the tab
 * is opened right away, inside the click, so no popup blocker stops it, and is pointed at the file once the link is
 * back).
 */
export function usePrivateFileOpen(source: PrivateFileSource) {
  const { t } = useI18n();
  // Toasts and error wording are only needed after a click; taken then, so a list of links costs nothing more.
  const toast = () => useToast();

  const href = ref(toValue(source.href));
  watch(
    () => toValue(source.href),
    (next) => {
      href.value = next;
      if (next) noteLinkSeen(next);
    },
    { immediate: true },
  );

  const opening = ref(false);

  async function openFresh(newTab: boolean) {
    if (!source.refresh) {
      toast().warning(t("uploads.linkStale"), { action: { label: t("uploads.reload"), handler: () => window.location.reload() } });
      return;
    }
    const tab = newTab ? window.open("", "_blank") : null;
    if (tab) tab.opener = null;
    opening.value = true;
    try {
      const url = (await source.refresh()) || "";
      if (!url) {
        tab?.close();
        toast().error(t("uploads.linkGone"));
        return;
      }
      href.value = url;
      noteLinkSeen(url);
      if (tab) tab.location.href = url;
      else if (newTab) window.open(url, "_blank", "noopener");
      else window.location.assign(url);
    } catch (err) {
      tab?.close();
      toast().error(useApi().resolveError(err));
    } finally {
      opening.value = false;
    }
  }

  /** Click handler for the file's link: lets a fresh link open natively, otherwise takes over. */
  function onOpen(event: MouseEvent, newTab = true) {
    if (opening.value) {
      event.preventDefault();
      return;
    }
    if (!isClient || isLinkFresh(href.value)) return;
    event.preventDefault();
    void openFresh(newTab);
  }

  return { href, opening, onOpen };
}
