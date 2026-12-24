import { ref } from "vue";
import type { CharityFile } from "~/types";

/** What the edit form sends (`PATCH …/files/{id}`); `folder_id` only when the file moves. */
export interface FileUpdateBody {
  name: string;
  tags: string[];
  expires_at: string | null;
  is_sensitive: boolean;
  folder_id?: string | null;
}

/**
 * A file's edit save, owned by the always-mounted list (not by the modal or panel body, which unmount on close or on a
 * step and would drop the answer). The save belongs to the charity it started in: an answer after a switch changes
 * nothing on screen.
 */
export function useFileSave(charityId: () => string, done: (updated: CharityFile, moved: boolean) => void | Promise<void>) {
  const api = useApi();
  const toast = useToast();
  const { t } = useI18n();
  /** The file being saved; one save at a time. */
  const savingId = ref<string | null>(null);

  async function save(file: CharityFile, body: FileUpdateBody, moved: boolean): Promise<CharityFile | null> {
    if (savingId.value) return null;
    const owner = charityId();
    savingId.value = file.id;
    try {
      const updated = await api.patch<CharityFile>(`/charities/${owner}/files/${file.id}`, body);
      if (owner !== charityId()) return null;
      toast.success(moved ? t("files.movedToFolder") : t("files.updated"));
      await done(updated, moved);
      return updated;
    } catch (err) {
      if (owner === charityId()) toast.error(api.resolveError(err));
      return null;
    } finally {
      savingId.value = null;
    }
  }

  return { savingId, save };
}
