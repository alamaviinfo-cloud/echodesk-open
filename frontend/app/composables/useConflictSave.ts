import type { ApiError } from "~/types";

export const STALE_CODE = "error.conflict.stale";

export function isStaleSave(err: unknown): boolean {
  const error = err as ApiError | null;
  return error?.status === 409 && error?.detail === STALE_CODE;
}

/** `If-Match` for a record version: the `updated_at` the form was opened with, quoted like an ETag. */
export function versionHeaders(updatedAt: string | null | undefined): HeadersInit | undefined {
  return updatedAt ? { "If-Match": `"${updatedAt}"` } : undefined;
}

export type ConflictOutcome<T> = { status: "saved"; value: T } | { status: "reloaded" } | { status: "cancelled" };

/**
 * A record save that notices when someone else saved first. The save is sent with the version the form
 * was opened with (`If-Match: "<updated_at>"`); when the server answers 409 `error.conflict.stale` the person picks:
 * - **Reload**: `reload()` shows the record's latest version; the form's own changes are dropped;
 * - **Save anyway**: the same save without `If-Match` (their changes win);
 * - closing the question keeps the form as it is, nothing is saved.
 * Any other error is thrown to the caller unchanged.
 */
export function useConflictSave() {
  const { choose } = useConfirm();
  const { t } = useI18n();

  async function save<T>(
    updatedAt: string | null | undefined,
    send: (headers: HeadersInit | undefined) => Promise<T>,
    reload: () => void | Promise<void>,
  ): Promise<ConflictOutcome<T>> {
    try {
      return { status: "saved", value: await send(versionHeaders(updatedAt)) };
    } catch (err) {
      if (!isStaleSave(err)) throw err;
    }
    const pick = await choose({
      title: t("conflictSave.title"),
      message: t("conflictSave.message"),
      choices: [
        { value: "reload", label: t("conflictSave.reload"), description: t("conflictSave.reloadHint") },
        { value: "overwrite", label: t("conflictSave.overwrite"), description: t("conflictSave.overwriteHint"), danger: true },
      ],
    });
    if (pick === "overwrite") return { status: "saved", value: await send(undefined) };
    if (pick === "reload") {
      await reload();
      return { status: "reloaded" };
    }
    return { status: "cancelled" };
  }

  return { save };
}
