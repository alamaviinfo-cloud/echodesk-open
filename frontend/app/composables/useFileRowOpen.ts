import { inject } from "vue";
import type { CharityFile } from "~/types";
import { FRESH_FILE_LINK } from "~/utils/privateFiles";
import { usePrivateFileOpen } from "~/composables/usePrivateFileOpen";

/** Opening a file of the files list: the list provides fresh links by file id. */
export function useFileRowOpen(file: () => CharityFile) {
  const fresh = inject(FRESH_FILE_LINK, null);
  return usePrivateFileOpen({
    href: () => file().download_url,
    refresh: fresh ? () => fresh(file().id) : undefined,
  });
}
