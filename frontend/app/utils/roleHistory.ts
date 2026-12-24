/** One row of `GET /rbac/charities/{id}/audit`: a role or membership change. */
export interface AccessHistoryEntry {
  id: string;
  action: string;
  created_at: string;
  actor_id: string | null;
  actor_name: string;
  target_user_id: string | null;
  target_name: string;
  role_id: string | null;
  role_name: string;
  permissions: string[];
}

/** Rows per page; the strip asks for one more to know whether there is anything behind "Show more". */
export const ROLE_HISTORY_PAGE = 20;

/** The actions the history has words for (`roles.history.actions.<action>`); others read as a generic change. */
export const HISTORY_ACTIONS = [
  "role_created", "role_deleted", "permission_granted", "permission_revoked", "role_assigned", "role_unassigned",
  "member_suspended", "member_activated", "member_removed",
] as const;

/** The query string of one page; `membershipId` narrows it to the changes made to one person. */
export function roleHistoryQuery(membershipId: string, offset: number): string {
  const params = new URLSearchParams({ offset: String(offset), limit: String(ROLE_HISTORY_PAGE + 1) });
  if (membershipId) params.set("membership_id", membershipId);
  return params.toString();
}
