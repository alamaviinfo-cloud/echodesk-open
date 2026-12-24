/**
 * Child files: the shapes of the backend's decisions, score, waiting list, visits, tasks, needs plan and the sealed
 * protection track (`api/orphans/{workflow_api,monitoring,protection}.py`). The file's own shapes are in
 * `types/orphans.ts`.
 */
import type { OrphanRow, OrphanStatus, PersonRef } from "~/types/orphans";

// ── the four-eyes workflow ──

export type DecisionKind = "accept_or_reject" | "suspend" | "reinstate" | "exit" | "readmit";
export type ProposalKind = Exclude<DecisionKind, "accept_or_reject">;
export type DecisionOutcome = "pending" | "approved" | "declined" | "returned" | "cancelled";

export interface OrphanDecision {
  id: string;
  orphan_id: string;
  file_number: string;
  kind: DecisionKind;
  from_status: OrphanStatus;
  to_status: OrphanStatus | "";
  reason: string;
  note: string;
  warnings: string[];
  outcome: DecisionOutcome;
  prepared_by: PersonRef | null;
  prepared_at: string;
  decided_by: PersonRef | null;
  decided_at: string | null;
  decision_note: string;
  decide_by: string | null;
  join_waiting_list: boolean;
  /** `decide` is false for the person who prepared it (four eyes; the server refuses it too). */
  can: { decide: boolean; cancel: boolean };
}

export interface ProposalInput {
  kind: ProposalKind;
  reason: string;
  note: string;
}

export interface ApproveInput {
  /** Only for a submitted file: accept (active) or reject (not_eligible). */
  to_status?: "active" | "not_eligible";
  reason?: string;
  note?: string;
  /** Accept: whether the file goes on the waiting list (left out: yes). */
  join_waiting_list?: boolean;
}

export interface MotherRemarriedAnswer {
  task_id: string;
  kind: "reassessment";
  due_on: string | null;
}

/** The short score on the file detail (`GET /{id}`). */
export interface OrphanScoreSummary {
  total: number | null;
  scored: boolean;
  waiting_points: number;
}

// ── priority score ──

export type ScoreCriterion = "orphanhood" | "financial" | "family_size" | "housing" | "health_education";

export interface ScoreAnswer {
  source: "file" | "assessment";
  field: string;
  level: string;
  value: unknown;
  points: number;
}

export interface ScoreCriterionRow {
  key: ScoreCriterion;
  weight: number;
  /** Absent (never `null`) when `has_hidden`: with the fixed point table they would give the hidden answers away. */
  raw?: number;
  max: number;
  points?: number;
  /** Only the answers the viewer may see; the others are left out. */
  answers: ScoreAnswer[];
  /** The criterion holds answers the viewer may not see: `raw` and `points` are left out. */
  has_hidden: boolean;
}

export interface ScoreExplanation {
  scored: boolean;
  /** Points of the criteria with hidden answers, for the whole score (never per criterion); 0 when none. */
  hidden_points: number;
  missing?: "assessment";
  assessment?: { id: string; code: string; version: number; visit_date: string | null } | null;
  criteria?: ScoreCriterionRow[];
}

export interface OrphanScore {
  orphan_id: string;
  file_number: string;
  scored: boolean;
  total: number | null;
  base: number | null;
  waiting_points: number;
  weights: Partial<Record<ScoreCriterion, number>>;
  explanation: ScoreExplanation;
  computed_at: string | null;
  decides_nothing: true;
}

// ── waiting list ──

export interface WaitingItem extends OrphanRow {
  rank: number;
  score: number | null;
  scored: boolean;
}

export interface WaitingList {
  items: WaitingItem[];
  count: number;
}

// ── visits and the wellbeing form ──

export type VisitKind = "intake" | "presence" | "reassessment";
export type VisitOutcome = "done" | "not_possible";
export type NotPossibleReason = "no_access" | "security" | "family_moved" | "family_refused" | "child_absent" | "other";
export type VisitSchool = "regular" | "irregular" | "not_attending" | "not_school_age";
export type VisitHealth = "good" | "fair" | "poor";
export type SupportReceived = "yes" | "partly" | "no";
export type WellbeingArea = "nutrition" | "shelter_care" | "protection" | "health" | "psychosocial" | "education";

export interface VisitInput {
  kind: VisitKind;
  outcome: VisitOutcome;
  not_possible_reason?: NotPossibleReason | "";
  visit_date: string;
  assessment_id?: string | null;
  client_uuid?: string;
  child_seen?: boolean | null;
  same_address?: boolean | null;
  same_caregiver?: boolean | null;
  school_attendance?: VisitSchool | null;
  health_status?: VisitHealth | null;
  support_received?: SupportReceived | null;
  new_needs?: string | null;
  note?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  gps_accuracy?: number | null;
}

export interface OrphanVisit {
  id: string;
  orphan_id: string;
  kind: VisitKind;
  outcome: VisitOutcome;
  not_possible_reason: NotPossibleReason | "";
  visit_date: string;
  visited_by: PersonRef | null;
  child_seen: boolean | null;
  same_address: boolean | null;
  same_caregiver: boolean | null;
  school_attendance: VisitSchool | "" | null;
  /** `null` also when held back: health values reach `orphans.health` holders only (each showing is logged). */
  health_status: VisitHealth | "" | null;
  support_received: SupportReceived | "" | null;
  new_needs: string | null;
  note: string | null;
  latitude: number | string | null;
  longitude: number | string | null;
  gps_accuracy: number | null;
  assessment_id: string | null;
  client_uuid: string | null;
  created_at: string;
}

export type WellbeingScores = Record<WellbeingArea, number>;

export interface WellbeingInput extends WellbeingScores {
  assessed_on: string;
  visit_id?: string | null;
  client_uuid?: string;
  note?: string;
}

/**
 * A recorded form. An area may come back `null`: the server hides the protection area from non-officers, and the
 * health and psychosocial scores from anyone without `orphans.health` (each showing to a holder is logged).
 */
export interface OrphanWellbeing extends Record<WellbeingArea, number | null> {
  id: string;
  orphan_id: string;
  visit_id: string | null;
  assessed_on: string;
  urgent_areas: WellbeingArea[];
  note: string;
  recorded_by: PersonRef | null;
  client_uuid: string | null;
  created_at: string;
}

// ── tasks ──

export type TaskKind = "suspension_decision" | "reassessment" | "urgent_wellbeing" | "complaint_review" | "duplicate_record";
export type TaskStatus = "open" | "done" | "cancelled";

export interface OrphanTask {
  id: string;
  orphan_id: string;
  file_number: string;
  kind: TaskKind;
  source: string;
  note: string;
  due_on: string | null;
  overdue: boolean;
  assigned_to: PersonRef | null;
  status: TaskStatus;
  outcome_note: string;
  decision_id: string | null;
  wellbeing_id: string | null;
  feedback_id: string | null;
  created_at: string;
  closed_by: PersonRef | null;
  closed_at: string | null;
}

// ── needs plan ──

export type GoalArea = "education" | "health" | "income" | "housing" | "food" | "psychosocial" | "documents" | "other";
export type GoalStatus = "planned" | "in_progress" | "achieved" | "not_achieved" | "cancelled";

export interface OrphanGoal {
  id: string;
  household_id: string;
  orphan_id: string | null;
  file_number: string | null;
  area: GoalArea;
  goal: string;
  responsible: PersonRef | null;
  due_on: string | null;
  status: GoalStatus;
  referral_note: string;
  outcome: string;
  next_review_on: string | null;
  last_reviewed_on: string | null;
  created_at: string;
  updated_at: string;
}

export interface GoalInput {
  area: GoalArea;
  goal: string;
  for_child?: boolean;
  responsible_id?: string | null;
  due_on?: string | null;
  status?: GoalStatus;
  referral_note?: string;
  outcome?: string;
  next_review_on?: string | null;
}

export type GoalUpdate = Partial<Omit<GoalInput, "for_child">> & { reviewed?: boolean };

// ── supervision ──

/** A file in a supervision list (`_file_row`) and the extras of its list. */
export interface SupervisionFileRow {
  orphan_id: string;
  file_number: string;
  full_name: string;
  status: OrphanStatus;
  responsible_worker: PersonRef | null;
  next_visit_date?: string | null;
  doc_type?: string;
  valid_until?: string | null;
  expired?: boolean;
  last_assessment?: string | null;
  /** `stale_files`: the latest done intake or presence visit, else the intake date or the day the file came in. */
  last_update?: string | null;
  household_code?: string;
  city?: string;
}

export interface DecisionWaitingRow {
  decision_id: string;
  orphan_id: string;
  file_number: string;
  kind: DecisionKind;
  prepared_at: string;
  days_waiting: number;
}

export type SupervisionCountKey =
  | "visits_due"
  | "visits_overdue"
  | "stale_files"
  | "intake_visit_missing"
  | "decisions_waiting"
  | "suspensions_near_deadline"
  | "tasks_open"
  | "tasks_overdue"
  | "documents_expiring"
  | "goals_review_due"
  | "reassessment_due";

export interface Supervision {
  today: string;
  counts: Record<SupervisionCountKey, number>;
  visits_due: SupervisionFileRow[];
  visits_overdue: SupervisionFileRow[];
  /** Open files without a done intake or presence visit within the visit interval plus a grace period. */
  stale_files: SupervisionFileRow[];
  intake_visit_missing: SupervisionFileRow[];
  decisions_waiting: DecisionWaitingRow[];
  suspensions_near_deadline: OrphanTask[];
  tasks: OrphanTask[];
  documents_expiring: SupervisionFileRow[];
  goals_review_due: OrphanGoal[];
  reassessment_due: SupervisionFileRow[];
}

// ── the sealed protection track (orphans.protection only) ──

export type ConcernType = "abuse" | "neglect" | "child_labour" | "early_marriage" | "exploitation" | "violence_at_home" | "other";
export type RiskLevel = "low" | "medium" | "high" | "immediate";
export type ConcernStatus = "draft" | "open" | "closed";
export type ConcernSource = "manual" | "assessment" | "wellbeing";

export interface ProtectionFollowUp {
  id: string;
  happened_on: string;
  note: string;
  next_follow_up_on: string | null;
  created_by: PersonRef | null;
  created_at: string;
}

export interface ProtectionConcern {
  id: string;
  /** Always sent; after the household's delete `id` is `null` and `code` is the code it had (the record stays). */
  household: { id: string | null; code: string };
  /** `id` is `null` once the file is gone (only the number it was opened on); `null` when it never named a file. */
  orphan: { id: string | null; file_number: string; full_name?: string } | null;
  source: ConcernSource;
  source_assessment_id: string | null;
  concern_type: ConcernType | "";
  risk_level: RiskLevel | "";
  status: ConcernStatus;
  observed: string;
  actions_taken: string;
  reported_to_ministry: boolean | null;
  ministry_report_reason: string;
  reported_on: string | null;
  next_follow_up_on: string | null;
  closing_note: string;
  opened_by: PersonRef | null;
  opened_at: string | null;
  closed_by: PersonRef | null;
  closed_at: string | null;
  created_at: string;
  updated_at: string;
  follow_ups?: ProtectionFollowUp[];
}

export interface ConcernInput {
  household_id: string;
  orphan_id?: string | null;
  concern_type: ConcernType;
  risk_level: RiskLevel;
  observed: string;
  actions_taken: string;
  next_follow_up_on?: string | null;
}

export type ConcernUpdate = Partial<Omit<ConcernInput, "household_id">> & { open?: boolean };

export interface FollowUpInput {
  happened_on: string;
  note: string;
  next_follow_up_on?: string | null;
}

export interface CloseConcernInput {
  reported_to_ministry: boolean;
  ministry_report_reason: string;
  reported_on?: string | null;
  closing_note: string;
}

export interface ProtectionLogRow {
  id: string;
  concern_id: string | null;
  user: PersonRef | null;
  action: "list" | "view" | "create" | "update" | "follow_up" | "close" | "reopen";
  detail: string;
  at: string;
}

/** The file a visit is collected for, as the phone keeps it offline (my files only, no other field). */
export interface VisitFileOption {
  id: string;
  file_number: string;
  full_name: string;
  next_visit_date: string | null;
  status: OrphanStatus;
}
