import type { StatusFamily } from "~/utils/status";
import type {
  DecisionKind, DecisionOutcome, OrphanDecision, ProposalKind, ScoreAnswer, ScoreCriterion,
} from "~/types/orphanWorkflow";
import type { OrphanCan, OrphanStatus } from "~/types/orphans";
import { STATUS_REASONS } from "~/utils/orphans";
import { VISITABLE_STATUSES } from "~/utils/orphanVisits";

/**
 * The four-eyes workflow on screen (backend `apps/orphans/workflow.py`). These rules only
 * decide which buttons to show and what a form must hold; the server checks every one of them again.
 */

export const DECISION_WARNINGS = [
  "no_household_assessment", "age_out_of_intake_range", "class_not_accepted", "documents_missing", "consents_missing", "imported",
] as const;
export const SCORE_CRITERIA = ["orphanhood", "financial", "family_size", "housing", "health_education"] as const satisfies readonly ScoreCriterion[];
/** The server's `NOTE_MIN`: a free-text reason has at least three characters. */
export const NOTE_MIN = 3;
export const NOTE_MAX = 1000;

/** Where a proposal takes the file when it is approved. */
export const PROPOSAL_TARGET: Record<ProposalKind, OrphanStatus> = {
  suspend: "suspended",
  reinstate: "active",
  exit: "exited",
  readmit: "candidate",
};

export type WorkflowAction = "submit" | ProposalKind | "mother_remarried";

/** What may be started from each status (the server's transition table). */
const FROM_STATUS: Partial<Record<OrphanStatus, readonly WorkflowAction[]>> = {
  in_verification: ["submit"],
  active: ["suspend", "exit", "mother_remarried"],
  suspended: ["reinstate", "exit", "mother_remarried"],
  awaiting_decision: ["mother_remarried"],
  exited: ["readmit"],
  not_eligible: ["readmit"],
};

/**
 * The file's workflow buttons. Preparing (submit, a proposal) is for the file's editors and the decide holders, and
 * only while no decision is open (one per file); "Mother remarried" opens a reassessment task, not a decision, so
 * it needs the edit right only.
 */
export function workflowActions(file: { status: OrphanStatus; pending_decision: OrphanDecision | null; can: Pick<OrphanCan, "edit" | "decide"> }): WorkflowAction[] {
  const mayPrepare = file.can.edit || file.can.decide;
  return (FROM_STATUS[file.status] ?? []).filter((action) => {
    if (action === "mother_remarried") return file.can.edit;
    return mayPrepare && !file.pending_decision;
  });
}

export type FilePrimary = "submit" | "visit";

/**
 * The file header shows one primary action and a "⋯" menu. The primary is the file's next
 * step: "Send for decision" while in verification, else a home visit for the file's editors (a candidate's first visit moves it
 * into verification). Proposals and "Mother remarried" are events, never the primary: they stay in the menu.
 */
export function fileHeaderActions(file: Parameters<typeof workflowActions>[0]): { primary: FilePrimary | null; menu: WorkflowAction[] } {
  const actions = workflowActions(file);
  const visit = file.can.edit && VISITABLE_STATUSES.includes(file.status);
  const primary: FilePrimary | null = actions.includes("submit") ? "submit" : visit ? "visit" : null;
  return { primary, menu: actions.filter((action) => action !== primary) };
}

/** Statuses whose next step is said under the file's name (`orphans.workflow.next.<status>`). */
export const NEXT_STEP_STATUSES: readonly OrphanStatus[] = ["candidate", "in_verification", "awaiting_decision"];

/** The reason codes a target status takes (none = free text only). */
export const reasonCodesFor = (target: OrphanStatus | ""): readonly string[] => (target ? STATUS_REASONS[target] ?? [] : []);

export interface ReasonInput {
  reason: string;
  note: string;
}

/**
 * An i18n key under `orphans.workflow.errors`, or "" when the reason holds: a status with codes needs one (`other` also
 * needs words); a status without codes takes none and a note of at least three characters.
 */
export function reasonError(target: OrphanStatus | "", input: ReasonInput): "" | "reasonRequired" | "noteRequired" {
  const codes = reasonCodesFor(target);
  const note = input.note.trim();
  if (codes.length) {
    if (!codes.includes(input.reason)) return "reasonRequired";
    if (input.reason === "other" && note.length < NOTE_MIN) return "noteRequired";
    return "";
  }
  return note.length < NOTE_MIN ? "noteRequired" : "";
}

/** A return or a decline always says why. */
export const noteError = (note: string): "" | "noteRequired" => (note.trim().length < NOTE_MIN ? "noteRequired" : "");

/**
 * The decide buttons of a pending decision for this viewer: shown to decide holders, disabled with the reason for
 * the person who prepared it (four eyes, owners too); decline is only for proposals (a submitted file is accepted,
 * rejected or returned).
 */
export function decisionButtons(decision: OrphanDecision, viewer: { decide: boolean }) {
  const pending = decision.outcome === "pending";
  const preparer = pending && viewer.decide && !decision.can.decide;
  return {
    show: pending && viewer.decide,
    enabled: pending && decision.can.decide,
    preparerBlocked: preparer,
    decline: decision.kind !== "accept_or_reject",
    cancel: pending && decision.can.cancel,
  };
}

/** The target a decision shows ("Kabul ya da ret" until the decider chooses). */
export const decisionTarget = (decision: OrphanDecision): OrphanStatus | "" => (decision.kind === "accept_or_reject" ? decision.to_status : decision.to_status || "");

export function outcomeFamily(outcome: DecisionOutcome): StatusFamily {
  if (outcome === "pending") return "waiting";
  if (outcome === "approved") return "done";
  if (outcome === "declined" || outcome === "returned") return "problem";
  return "closed";
}

// ── score explanation ──

/** Fields whose value is a code with words in the assessments overlay (`assessments.choices.<group>.<code>`). */
export const SCORE_CODED_FIELDS: Record<string, string> = {
  monthly_income_band: "income_band",
  housing_problems: "housing_problems",
};

export const SCORE_ANSWER_FIELDS = [
  "orphan_class", "caregiver_birth_year", "attends_school", "monthly_income_band", "income_sources", "has_debt", "other_aid",
  "working_members", "total_members", "elderly_over_60", "housing_type", "housing_problems", "heating", "members_with_disability",
  "wg", "chronic_illness", "health_need", "school_age_out_of_school",
] as const;

/** The answer's words key (`wg_seeing`, `wg_walking` … share one wording). */
export const scoreAnswerKey = (answer: Pick<ScoreAnswer, "field">) => (answer.field.startsWith("wg_") ? "wg" : answer.field);

/** A plain value for `{value}`: numbers and words as they are, lists joined, yes/no left to the wording. */
export function scoreValueText(value: unknown, word: (code: string) => string): string {
  if (value === null || value === undefined || value === "") return "";
  if (Array.isArray(value)) return value.map((item) => word(String(item))).join(", ");
  if (typeof value === "boolean") return "";
  return word(String(value));
}
