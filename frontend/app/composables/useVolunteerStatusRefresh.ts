import type { Volunteer } from "~/types";

/**
 * Refresh the status: asks first, saying what changes (only active / inactive / at risk, worked out from the last
 * activity; the date itself stays), then `POST …/refresh-status` and a toast that names the result — the new status,
 * or that it was already up to date. Returns the volunteer the server sent back, or null (said no, or it failed).
 */
export function useVolunteerStatusRefresh() {
  const { t } = useI18n();
  const api = useApi();
  const toast = useToast();
  const dialog = useConfirm();

  const statusWord = (status: string) => t(`volunteers.status.${status}`);

  async function refresh(charityId: string, volunteer: Volunteer): Promise<Volunteer | null> {
    const asked = await dialog.confirm({
      title: t("volunteers.refreshConfirm.title"),
      message: t("volunteers.refreshConfirm.message", { status: statusWord(volunteer.status) }),
      confirmText: t("volunteers.refreshConfirm.action"),
      subject: volunteer.full_name,
    });
    if (!asked) return null;
    try {
      const next = await api.post<Volunteer>(`/charities/${charityId}/volunteers/${volunteer.id}/refresh-status`);
      if (next.status === volunteer.status) toast.success(t("volunteers.refreshResult.same", { status: statusWord(next.status) }));
      else toast.success(t("volunteers.refreshResult.changed", { from: statusWord(volunteer.status), to: statusWord(next.status) }));
      return next;
    } catch (err) {
      toast.error(api.resolveError(err));
      return null;
    }
  }

  return { refresh };
}
