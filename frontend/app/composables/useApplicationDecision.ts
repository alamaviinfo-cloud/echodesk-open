import { computed, ref, watch, type Ref } from "vue";
import type { ApiError } from "~/types";
import type { ApplicationDetail } from "~/types/applications";
import { useApplicationAccess } from "~/composables/useApplicationAccess";

export type ApplicationAction = "accept" | "merge" | "reject";
/** done: decided here; conflict: decided elsewhere (reloaded); stale: answered after another record was opened. */
export type DecisionOutcome = "done" | "conflict" | "failed" | "stale" | "cancelled";

/**
 * Accept / merge / reject of one application, shared by its page and its panel. Every question names the applicant
 * (`subject`) and asks for a note. An answer is kept only while the same application in the same charity is still
 * shown, and a question answered after another record was opened is dropped; a 409/400 shows the application as it
 * is now.
 */
export function useApplicationDecision(app: Ref<ApplicationDetail | null>, base: () => string, reload: () => void) {
  const { t } = useI18n();
  const api = useApi();
  const toast = useToast();
  const dialog = useConfirm();
  const access = useApplicationAccess();
  const busy = ref<ApplicationAction | "delete" | null>(null);
  const open = computed(() => app.value?.status === "new" || app.value?.status === "duplicate");
  const canEdit = computed(() => !!app.value && access.can(app.value.kind, "edit"));
  const canDelete = computed(() => !!app.value && access.can(app.value.kind, "delete"));
  const subject = () => app.value?.applicant_name || app.value?.reference_code || undefined;

  async function decide(action: ApplicationAction): Promise<DecisionOutcome> {
    if (!app.value) return "cancelled";
    const pinned = { target: app.value.id, url: base() };
    const note = await dialog.prompt({
      title: t(`applications.review.${action}Title`),
      message: t(`applications.review.${action}Message.${app.value.kind}`),
      confirmText: t(`applications.review.${action}`),
      inputLabel: t("applications.review.note"),
      placeholder: t("applications.review.notePlaceholder"),
      danger: action === "reject",
      subject: subject(),
    });
    if (note === null) return "cancelled";
    return send(action, note, pinned);
  }

  /** `pinned`: the application and address a question was asked about; nothing is sent once another one is shown. */
  async function send(action: ApplicationAction, note: string, pinned: { target: string; url: string }): Promise<DecisionOutcome> {
    const { target, url } = pinned;
    const stillShown = () => app.value?.id === target && base() === url;
    if (!stillShown()) return "cancelled";
    busy.value = action;
    try {
      const answer = await api.post<ApplicationDetail>(`${url}/${action}`, { note });
      if (!stillShown()) return "stale";
      app.value = answer;
      toast.success(t(`applications.review.done.${action}`));
      return "done";
    } catch (err) {
      if (!stillShown()) return "failed";
      toast.error(api.resolveError(err));
      const status = (err as ApiError).status;
      // 409: decided elsewhere, turned into a match on accept, or a ticked record is joined to someone else by now;
      // 400: a proposal no longer holds. Show the application (and its proposals) as they are now.
      if (status === 409 || status === 400) {
          reload();
        return "conflict";
      }
      return "failed";
    } finally {
      busy.value = null;
    }
  }

  /** Deletes after a named question; true once the server deleted it. */
  async function remove(): Promise<boolean> {
    const ok = await dialog.confirm({ message: t("applications.review.deleteConfirm"), danger: true, confirmText: t("common.delete"), subject: subject() });
    if (!ok) return false;
    busy.value = "delete";
    try {
      await api.delete(base());
      toast.success(t("applications.review.deleted"));
      return true;
    } catch (err) {
      toast.error(api.resolveError(err));
      busy.value = null;
      return false;
    }
  }

  return { busy, open, canEdit, canDelete, decide, remove };
}
