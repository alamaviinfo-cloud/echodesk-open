import type { StatusFamily } from "~/utils/status";
import type { CloseConcernInput, ConcernStatus, ConcernType, ProtectionConcern, RiskLevel } from "~/types/orphanWorkflow";

/**
 * The sealed protection track on screen (backend `api/orphans/protection.py`). Only `orphans.protection` holders ever
 * reach this: no tab, page, menu entry, count or request exists for anyone else.
 */

export const CONCERN_TYPES = [
  "abuse", "neglect", "child_labour", "early_marriage", "exploitation", "violence_at_home", "other",
] as const satisfies readonly ConcernType[];
export const RISK_LEVELS = ["low", "medium", "high", "immediate"] as const satisfies readonly RiskLevel[];
export const CONCERN_STATUSES = ["draft", "open", "closed"] as const satisfies readonly ConcernStatus[];
export const REASON_MIN = 3;
export const TEXT_MAX = 10000;

export function riskFamily(risk: RiskLevel | ""): StatusFamily {
  if (risk === "immediate" || risk === "high") return "problem";
  if (risk === "medium") return "waiting";
  return "draft";
}

export function concernFamily(status: ConcernStatus): StatusFamily {
  if (status === "open") return "active";
  if (status === "closed") return "closed";
  return "draft";
}

/** Higher risk first, then the nearest follow-up (an officer's working order). */
export function concernOrder(a: ProtectionConcern, b: ProtectionConcern): number {
  const rank = (c: ProtectionConcern) => (c.risk_level ? RISK_LEVELS.indexOf(c.risk_level) : -1);
  if (rank(a) !== rank(b)) return rank(b) - rank(a);
  return (a.next_follow_up_on ?? "9999").localeCompare(b.next_follow_up_on ?? "9999");
}

export interface CloseDraft {
  reported: "" | "yes" | "no";
  reason: string;
  reported_on: string;
  closing_note: string;
}

export const emptyCloseDraft = (): CloseDraft => ({ reported: "", reason: "", reported_on: "", closing_note: "" });

/**
 * Closing needs the ministry question answered both ways ("reported: yes / no") and why, and the day it was
 * reported when yes (the server's ministry_report_required / ministry_reason_required / reported_on_required).
 */
export function closeErrors(draft: CloseDraft, today: string): Partial<Record<"reported" | "reason" | "reported_on", string>> {
  const errors: Partial<Record<"reported" | "reason" | "reported_on", string>> = {};
  if (!draft.reported) errors.reported = "orphans.protection.errors.reportedRequired";
  if (draft.reason.trim().length < REASON_MIN) errors.reason = "orphans.protection.errors.reasonRequired";
  if (draft.reported === "yes") {
    if (!draft.reported_on) errors.reported_on = "orphans.protection.errors.reportedOnRequired";
    else if (draft.reported_on > today) errors.reported_on = "orphans.protection.errors.dateInFuture";
  }
  return errors;
}

export function closeBody(draft: CloseDraft): CloseConcernInput {
  return {
    reported_to_ministry: draft.reported === "yes",
    ministry_report_reason: draft.reason.trim(),
    reported_on: draft.reported === "yes" ? draft.reported_on : null,
    closing_note: draft.closing_note.trim(),
  };
}

/** A draft opens once it has a type and a risk level (`concern_incomplete` otherwise). */
export const canOpenDraft = (concern: Pick<ProtectionConcern, "status" | "concern_type" | "risk_level">) =>
  concern.status === "draft" && !!concern.concern_type && !!concern.risk_level;
