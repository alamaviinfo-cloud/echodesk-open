import type {
  NotPossibleReason, OrphanVisit, OrphanWellbeing, SupportReceived, VisitFileOption, VisitHealth, VisitInput, VisitKind, VisitOutcome, VisitSchool,
  WellbeingArea, WellbeingInput,
} from "~/types/orphanWorkflow";
import type { OrphanRow, OrphanStatus } from "~/types/orphans";
import type { GpsPoint } from "~/utils/assessments/form";
import { addDaysIso } from "~/utils/date";
import { errorCodeOf, type QueueEntry, type QueuePanelEntry, type QueueResult } from "~/utils/offlineQueue";
import { surveyDbName } from "~/utils/surveys/surveyDb";
import { isTransient, newUuid } from "~/utils/surveys/sync";

/**
 * Orphan visits on a phone: the form's rules, the item the offline queue keeps
 * and the adapter that sends it. One item = one visit and, optionally, its wellbeing form; each carries its own
 * `client_uuid`, so a re-send answers 200 with the first record and nothing is stored twice.
 */

export const VISIT_KINDS = ["intake", "presence", "reassessment"] as const satisfies readonly VisitKind[];
export const VISIT_OUTCOMES = ["done", "not_possible"] as const satisfies readonly VisitOutcome[];
export const NOT_POSSIBLE_REASONS = [
  "no_access", "security", "family_moved", "family_refused", "child_absent", "other",
] as const satisfies readonly NotPossibleReason[];
export const VISIT_SCHOOL = ["regular", "irregular", "not_attending", "not_school_age"] as const satisfies readonly VisitSchool[];
export const VISIT_HEALTH = ["good", "fair", "poor"] as const satisfies readonly VisitHealth[];
export const SUPPORT_RECEIVED = ["yes", "partly", "no"] as const satisfies readonly SupportReceived[];
export const WELLBEING_AREAS = [
  "nutrition", "shelter_care", "protection", "health", "psychosocial", "education",
] as const satisfies readonly WellbeingArea[];
/** 1 = serious (opens an urgent task on the server) … 4 = good. */
export const WELLBEING_LEVELS = [1, 2, 3, 4] as const;
/** The files a field worker visits: open ones (closed files get no visits). */
export const VISITABLE_STATUSES: readonly OrphanStatus[] = ["candidate", "in_verification", "awaiting_decision", "active", "suspended"];
export const VISIT_SYNC_BATCH = 20;
export const VISIT_NOTE_MAX = 5000;
export const NEW_NEEDS_MAX = 500;

/** Under the survey prefix, so the survey wipe and its pruning cover it (see `utils/offlineQueue.ts`). */
export const orphanVisitDbName = (userId: string, charityId: string) => `${surveyDbName(userId, charityId)}:orphan-visits`;

/** Only what the phone needs to pick a child offline: no class, no address, nothing else of the file. */
export function visitFileOption(row: OrphanRow): VisitFileOption {
  return { id: row.id, file_number: row.file_number, full_name: row.full_name, next_visit_date: row.next_visit_date, status: row.status };
}

/**
 * What the device keeps of a file (IndexedDB, for an offline reload): the number, the next visit and the status, no
 * name. The assessments' queue keeps no list of people at all, so a lost phone must not carry a roster of the children a worker
 * visits; the name is on screen only while the list came from the server in this tab.
 */
export const storedVisitFile = (file: VisitFileOption): VisitFileOption => ({ ...file, full_name: "" });

/** "number · name", or the number alone when the name is not known here (a list read back from the device). */
export const fileLabel = (file: Pick<VisitFileOption, "file_number" | "full_name">) =>
  file.full_name ? `${file.file_number} · ${file.full_name}` : file.file_number;

// ── the form ──

export type YesNo = "" | "yes" | "no";

export interface VisitFormState {
  orphan_id: string;
  kind: VisitKind;
  outcome: VisitOutcome;
  not_possible_reason: NotPossibleReason | "";
  visit_date: string;
  child_seen: YesNo;
  same_address: YesNo;
  same_caregiver: YesNo;
  school_attendance: VisitSchool | "";
  health_status: VisitHealth | "";
  support_received: SupportReceived | "";
  new_needs: string;
  note: string;
  gps: GpsPoint | null;
  with_wellbeing: boolean;
  wellbeing: Record<WellbeingArea, number | null>;
  wellbeing_note: string;
  /** Kept across "Edit" after a refusal: a re-send is the same request (nothing stored twice). */
  client_uuid: string;
  wellbeing_uuid: string;
}

export function emptyVisitForm(today: string, orphanId = "", kind: VisitKind = "presence"): VisitFormState {
  return {
    orphan_id: orphanId, kind, outcome: "done", not_possible_reason: "", visit_date: today,
    child_seen: "", same_address: "", same_caregiver: "", school_attendance: "", health_status: "", support_received: "",
    new_needs: "", note: "", gps: null,
    with_wellbeing: false,
    wellbeing: { nutrition: null, shelter_care: null, protection: null, health: null, psychosocial: null, education: null },
    wellbeing_note: "",
    client_uuid: newUuid(), wellbeing_uuid: newUuid(),
  };
}

/** The visit a file needs next: an intake visit while it is a candidate, else a presence visit. */
export function suggestedKind(status: OrphanStatus | undefined): VisitKind {
  return status === "candidate" ? "intake" : "presence";
}

export type VisitFormField = "orphan_id" | "visit_date" | "not_possible_reason" | "note" | "new_needs" | "wellbeing";
/** An i18n key under `orphans.visits.errors` per field. */
export type VisitFormErrors = Partial<Record<VisitFormField, string>>;

/** What the form must fix before queueing (the server checks the same: date_in_future, reason_required …). */
export function visitFormErrors(state: VisitFormState, today: string): VisitFormErrors {
  const errors: VisitFormErrors = {};
  if (!state.orphan_id) errors.orphan_id = "orphans.visits.errors.childRequired";
  if (!state.visit_date) errors.visit_date = "orphans.visits.errors.dateRequired";
  else if (state.visit_date > today) errors.visit_date = "orphans.visits.errors.dateInFuture";
  if (state.outcome === "not_possible") {
    if (!state.not_possible_reason) errors.not_possible_reason = "orphans.visits.errors.reasonRequired";
    else if (state.not_possible_reason === "other" && !state.note.trim()) errors.note = "orphans.visits.errors.noteRequired";
  }
  if (state.note.length > VISIT_NOTE_MAX) errors.note = "orphans.visits.errors.tooLong";
  if (state.new_needs.length > NEW_NEEDS_MAX) errors.new_needs = "orphans.visits.errors.tooLong";
  if (state.outcome === "done" && state.with_wellbeing && WELLBEING_AREAS.some((area) => !state.wellbeing[area])) {
    errors.wellbeing = "orphans.visits.errors.wellbeingIncomplete";
  }
  return errors;
}

const yesNo = (value: YesNo): boolean | null => (value === "" ? null : value === "yes");
const fromBool = (value: boolean | null | undefined): YesNo => (value === true ? "yes" : value === false ? "no" : "");

// ── the queue item ──

export interface VisitSyncItem {
  client_uuid: string;
  orphan_id: string;
  visit: VisitInput;
  wellbeing: WellbeingInput | null;
}

export interface QueuedVisit extends QueueEntry<VisitSyncItem>, QueuePanelEntry {
  /** The file as the queue keeps it: its number only (the entry may be stored on the device; no child's name). */
  household_label: string;
  /** The visit kind's words. */
  round_name: string;
}

/** The request bodies: a visit not made sends only its reason (and note); findings and wellbeing only for a done one. */
export function buildVisitItem(state: VisitFormState): VisitSyncItem {
  const done = state.outcome === "done";
  const visit: VisitInput = {
    kind: state.kind,
    outcome: state.outcome,
    not_possible_reason: done ? "" : state.not_possible_reason,
    visit_date: state.visit_date,
    client_uuid: state.client_uuid,
    note: state.note.trim() || null,
    latitude: state.gps?.lat ?? null,
    longitude: state.gps?.lng ?? null,
    gps_accuracy: state.gps?.accuracy ?? null,
  };
  if (done) {
    Object.assign(visit, {
      child_seen: yesNo(state.child_seen),
      same_address: yesNo(state.same_address),
      same_caregiver: yesNo(state.same_caregiver),
      school_attendance: state.school_attendance || null,
      health_status: state.health_status || null,
      support_received: state.support_received || null,
      new_needs: state.new_needs.trim() || null,
    });
  }
  // Coordinates with six decimals, as the server stores them.
  if (visit.latitude !== null && visit.latitude !== undefined) visit.latitude = Number(visit.latitude.toFixed(6));
  if (visit.longitude !== null && visit.longitude !== undefined) visit.longitude = Number(visit.longitude.toFixed(6));
  const wellbeing: WellbeingInput | null = done && state.with_wellbeing
    ? {
        assessed_on: state.visit_date,
        client_uuid: state.wellbeing_uuid,
        note: state.wellbeing_note.trim(),
        ...(Object.fromEntries(WELLBEING_AREAS.map((area) => [area, state.wellbeing[area] ?? 0])) as Record<WellbeingArea, number>),
      }
    : null;
  return { client_uuid: state.client_uuid, orphan_id: state.orphan_id, visit, wellbeing };
}

/** "Edit" after a refusal: the same child and both keys, the answers as they were. */
export function visitFormFromItem(item: VisitSyncItem): VisitFormState {
  const v = item.visit;
  const w = item.wellbeing;
  const gps = typeof v.latitude === "number" && typeof v.longitude === "number" ? { lat: v.latitude, lng: v.longitude, accuracy: v.gps_accuracy ?? null } : null;
  return {
    orphan_id: item.orphan_id, kind: v.kind, outcome: v.outcome, not_possible_reason: v.not_possible_reason ?? "",
    visit_date: v.visit_date,
    child_seen: fromBool(v.child_seen), same_address: fromBool(v.same_address), same_caregiver: fromBool(v.same_caregiver),
    school_attendance: v.school_attendance ?? "", health_status: v.health_status ?? "", support_received: v.support_received ?? "",
    new_needs: v.new_needs ?? "", note: v.note ?? "", gps,
    with_wellbeing: !!w,
    wellbeing: Object.fromEntries(WELLBEING_AREAS.map((area) => [area, w ? w[area] : null])) as Record<WellbeingArea, number | null>,
    wellbeing_note: w?.note ?? "",
    client_uuid: item.client_uuid,
    wellbeing_uuid: w?.client_uuid ?? newUuid(),
  };
}

/**
 * The two keys a form sends for a child: the opened form's own for its child (a re-send after "Edit" is the same
 * request), fresh ones for any other child.
 */
export function visitKeysFor(initial: Pick<VisitFormState, "orphan_id" | "client_uuid" | "wellbeing_uuid">, orphanId: string) {
  return initial.orphan_id && orphanId !== initial.orphan_id
    ? { client_uuid: newUuid(), wellbeing_uuid: newUuid() }
    : { client_uuid: initial.client_uuid, wellbeing_uuid: initial.wellbeing_uuid };
}

export function queuedVisit(item: VisitSyncItem, meta: { household_label: string; round_name: string }, now = new Date()): QueuedVisit {
  return { client_uuid: item.client_uuid, item, ...meta, status: "queued", error: null, created_at: now.toISOString() };
}

// ── sending ──

export interface VisitPostApi {
  visit(orphanId: string, body: VisitInput): Promise<Pick<OrphanVisit, "id">>;
  wellbeing(orphanId: string, body: WellbeingInput): Promise<unknown>;
}

/**
 * The queue's `sync` for visits: one request per visit (201 = stored, 200 = it was stored before), then its wellbeing
 * form linked to the visit. A refusal (4xx) is `rejected` with its code; no answer, a 5xx, 408 or 429 is `retry` for
 * this item and every one after it (the network is likely gone; the queue tries again with its backoff).
 */
export function visitSyncAdapter(post: VisitPostApi) {
  return {
    async sync(items: VisitSyncItem[]): Promise<{ results: QueueResult[] }> {
      const results: QueueResult[] = [];
      let down: string | null = null;
      for (const item of items) {
        if (down) {
          results.push({ client_uuid: item.client_uuid, status: "retry", error: down });
          continue;
        }
        try {
          const visit = await post.visit(item.orphan_id, item.visit);
          if (item.wellbeing) await post.wellbeing(item.orphan_id, { ...item.wellbeing, visit_id: visit.id });
          results.push({ client_uuid: item.client_uuid, status: "created" });
        } catch (err) {
          if (isTransient(err)) {
            down = (err as { status?: number })?.status ? errorCodeOf(err) : "errors.network";
            results.push({ client_uuid: item.client_uuid, status: "retry", error: down });
          } else {
            results.push({ client_uuid: item.client_uuid, status: "rejected", error: errorCodeOf(err) });
          }
        }
      }
      return { results };
    },
  };
}

// ── what the file shows ──

/**
 * The areas of a recorded wellbeing form one viewer sees. A protection score of 1 always opens a sealed protection
 * record, so the protection area (its score and its "urgent" mark) is shown to `orphans.protection` holders only. An
 * area the server held back (`null`: health and psychosocial without `orphans.health`) is left out, and so is its
 * "urgent" mark, which would tell the held-back score.
 */
export function wellbeingShown(row: Pick<OrphanWellbeing, WellbeingArea | "urgent_areas">, officer: boolean) {
  const seen = (area: WellbeingArea) => officer || area !== "protection";
  const sent = (area: WellbeingArea) => row[area] !== null && row[area] !== undefined;
  return {
    areas: WELLBEING_AREAS.filter((area) => seen(area) && sent(area)).map((area) => ({ area, value: row[area] as number })),
    urgent: row.urgent_areas.filter((area) => seen(area) && sent(area)),
  };
}

/** The family of a visit on the file's list: a visit not made is a problem to look at. */
export const visitFamily = (visit: Pick<OrphanVisit, "outcome">) => (visit.outcome === "done" ? "done" : "problem");

