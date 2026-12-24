import type { BeneficiaryStatus, Membership, VolunteerStatus } from "~/types";
import type { ApplicationStatus } from "~/types/applications";
import type { StatusFamily } from "~/utils/status";

/**
 * Each module's status → family map for the status badges. The same meaning gets the same family everywhere:
 * approved/sent → done, rejected/overdue/suspended → problem, cancelled/archived/inactive → closed, "waiting for
 * someone" → waiting, "running" → active.
 */
type FamilyMap<S extends string> = Readonly<Record<S, StatusFamily>>;

export const ADMIN_MEMBER_FAMILY: FamilyMap<Membership["status"]> = { active: "active", pending: "waiting", suspended: "problem" };

export const APPLICATION_FAMILY: FamilyMap<ApplicationStatus> = { new: "waiting", duplicate: "problem", accepted: "done", rejected: "problem" };

export const BENEFICIARY_FAMILY: FamilyMap<BeneficiaryStatus> = {
  registered: "draft", verified: "active", served: "done", inactive: "closed", archived: "closed",
};

/** A distribution's own status (values from the backend's choices; not typed as a union on the frontend). */
export const DISTRIBUTION_FAMILY: FamilyMap<"planned" | "distributed" | "cancelled"> = {
  planned: "draft", distributed: "done", cancelled: "closed",
};

/** Beneficiary feedback (complaint, suggestion …): new and in review both wait for someone (in_review is "waiting" everywhere). */
export const FEEDBACK_FAMILY: FamilyMap<"new" | "in_review" | "resolved" | "closed"> = {
  new: "waiting", in_review: "waiting", resolved: "done", closed: "closed",
};

export const VOLUNTEER_FAMILY: FamilyMap<VolunteerStatus> = {
  applied: "waiting", under_review: "waiting", approved: "done", active: "active", inactive: "closed", rejected: "problem", risk: "problem", leaved: "closed",
};
