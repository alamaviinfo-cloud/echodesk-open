import type { GoalArea, GoalInput, GoalStatus, GoalUpdate, OrphanGoal } from "~/types/orphanWorkflow";
import type { StatusFamily } from "~/utils/status";

/** The needs plan's goal form (the backend's `GoalIn` / `GoalUpdate`). */
export const GOAL_AREAS = ["education", "health", "income", "housing", "food", "psychosocial", "documents", "other"] as const satisfies readonly GoalArea[];
export const GOAL_STATUSES = ["planned", "in_progress", "achieved", "not_achieved", "cancelled"] as const satisfies readonly GoalStatus[];
const OPEN: readonly GoalStatus[] = ["planned", "in_progress"];

export interface GoalDraft {
  area: GoalArea;
  goal: string;
  for_child: boolean;
  responsible_id: string;
  due_on: string;
  status: GoalStatus;
  referral_note: string;
  outcome: string;
}

export function goalDraft(goal: OrphanGoal | null): GoalDraft {
  return {
    area: goal?.area ?? "education",
    goal: goal?.goal ?? "",
    for_child: goal ? goal.orphan_id !== null : true,
    responsible_id: goal?.responsible?.id ?? "",
    due_on: goal?.due_on ?? "",
    status: goal?.status ?? "planned",
    referral_note: goal?.referral_note ?? "",
    outcome: goal?.outcome ?? "",
  };
}

/** The request body. */
export function goalBody(draft: GoalDraft, create: true): GoalInput;
export function goalBody(draft: GoalDraft, create: false): GoalUpdate;
export function goalBody(draft: GoalDraft, create: boolean): GoalInput | GoalUpdate {
  const body: GoalInput = {
    area: draft.area,
    goal: draft.goal.trim(),
    responsible_id: draft.responsible_id || null,
    due_on: draft.due_on || null,
    status: draft.status,
    referral_note: draft.referral_note.trim(),
    outcome: draft.outcome.trim(),
  };
  if (create) return { ...body, for_child: draft.for_child };
  return body;
}

export const goalOpen = (goal: Pick<OrphanGoal, "status">) => OPEN.includes(goal.status);
export const reviewDue = (goal: Pick<OrphanGoal, "status" | "next_review_on">, today: string) =>
  goalOpen(goal) && !!goal.next_review_on && goal.next_review_on <= today;

export function goalFamily(status: GoalStatus): StatusFamily {
  if (status === "achieved") return "done";
  if (status === "in_progress") return "active";
  if (status === "not_achieved") return "problem";
  if (status === "cancelled") return "closed";
  return "draft";
}
