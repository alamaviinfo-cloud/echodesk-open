import type { ApiError } from "~/types";
import type { ChangeAction, ChangeEntry, ChangePage, RevertResult } from "~/types/history";
import { fieldLabel } from "~/utils/fieldLabel";
import { historyQueryString } from "~/utils/history";

export interface UndoTarget {
  /** "app_label.Model" as the change history names it, e.g. "beneficiaries.Household". */
  model: string;
  objectId: string;
  action: ChangeAction;
}

const isConflict = (err: unknown) => (err as ApiError | null)?.status === 409 && (err as ApiError).detail === "error.history.conflict";

/**
 * "Undo" on a success toast, only where the server can really undo: after a change the
 * caller has made, it reads the newest change-history entry this person wrote for that record and offers the undo
 * only when the server says `can_revert`. The undo is the history's own revert (`/history/<entry>/revert`), never a
 * client-side copy.
 */
export function useHistoryUndo() {
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();
  const dialog = useConfirm();
  const { t, te } = useI18n();

  async function latest(charityId: string, target: UndoTarget): Promise<ChangeEntry | null> {
    const query = historyQueryString({ model: target.model, object_id: target.objectId, action: target.action, mine: true, limit: 1 });
    const page = await api.get<ChangePage>(`/charities/${charityId}/history?${query}`);
    const entry = page.results[0];
    return entry && entry.object_id === target.objectId && entry.can_revert && !entry.reverted_at ? entry : null;
  }

  async function revert(charityId: string, entry: ChangeEntry, after?: () => unknown) {
    // A different organization is open now: its screen is not where this undo belongs.
    if (charity.current.value?.id !== charityId) return;
    const path = `/charities/${charityId}/history/${entry.id}/revert`;
    try {
      let result: RevertResult | null;
      try {
        result = await api.post<RevertResult>(path, {});
      } catch (err) {
        if (!isConflict(err)) throw err;
        const force = await dialog.confirm({
          title: t("history.revert.conflictTitle"),
          message: t("history.revert.conflict"),
          confirmText: t("history.revert.force"),
          danger: true,
        });
        result = force ? await api.post<RevertResult>(path, { force: true }) : null;
      }
      if (!result) return;
      toast.success(t("history.revert.done", { n: result.reverted }, result.reverted));
      if (result.lost_fields.length) {
        toast.warning(t("history.revert.lostFields", { fields: result.lost_fields.map((field) => fieldLabel(field, t, te)).join(", ") }));
      }
      await after?.();
    } catch (err) {
      toast.error(api.resolveError(err));
    }
  }

  /** The success toast for a change just made, with "Undo" when the server can undo it. */
  async function success(message: string, target: UndoTarget, after?: () => unknown): Promise<void> {
    const charityId = charity.current.value?.id;
    if (!charityId) {
      toast.success(message);
      return;
    }
    let entry: ChangeEntry | null = null;
    try {
      entry = await latest(charityId, target);
    } catch {
      entry = null; // No undo offered; the change itself succeeded.
    }
    if (!entry || charity.current.value?.id !== charityId) {
      toast.success(message);
      return;
    }
    const found = entry;
    toast.success(message, { action: { label: t("common.undo"), handler: () => revert(charityId, found, after) } });
  }

  /**
   * The toast after a record was deleted; "Undo" brings it back (`after` reopens it or reloads the list). Callers
   * that leave the page do not wait for it. Never used for money records or for a child's or beneficiary's record.
   */
  const deleted = (message: string, model: string, objectId: string, after?: () => unknown) => success(message, { model, objectId, action: "delete" }, after);
  /** The toast after one change to a record (archived, status); "Undo" puts the old values back. */
  const changed = (message: string, model: string, objectId: string, after?: () => unknown) => success(message, { model, objectId, action: "update" }, after);

  return { success, deleted, changed };
}
