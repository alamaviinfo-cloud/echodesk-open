import type { AssessmentIn, AssessmentRound, AssessmentSyncItem, AssessmentSyncResult } from "~/types/assessments";
import {
  createOfflineCollector, syncOfflineQueue, type OfflineSyncHooks, type OfflineSyncReport, type QueueEntry,
} from "~/utils/offlineQueue";
import { surveyDbName } from "~/utils/surveys/surveyDb";
import { newUuid } from "~/utils/surveys/sync";

/**
 * The phone's household assessments: an IndexedDB database per person and
 * organization named `echodesk-survey:<user>:<charity>:assessments`. The survey prefix is on purpose: the survey
 * wipe on sign-out and 'Shared device' (`wipeSurveyDbs`), its keep-unsent variant and its pruning of other people's
 * databases (the user is the second part of the name) cover this database with no code of their own. Same stores as
 * a survey database: `surveys` holds the cached rounds, `outbox` the submissions not sent yet, `meta` the
 * "not shared" mark. Written only when storing is allowed (`mayStoreSurveys`); otherwise the queue is this tab's.
 * The machinery is the shared offline queue (`utils/offlineQueue.ts`), which orphan visits use too.
 */
export const assessmentDbName = (userId: string, charityId: string) => `${surveyDbName(userId, charityId)}:assessments`;

export const ASSESSMENT_SYNC_BATCH = 20;

export interface QueuedAssessment extends QueueEntry<AssessmentSyncItem> {
  round_name: string;
  /** The household as the queue shows it (a code or the head typed on this device). */
  household_label: string;
}

/** A filled form as a queue entry: a new `client_uuid` (kept across retries; an edit after a refusal gets a new one). */
export function queuedAssessment(payload: AssessmentIn, meta: { round_name: string; household_label: string }, now = new Date()): QueuedAssessment {
  const clientUuid = newUuid();
  const at = now.toISOString();
  return { client_uuid: clientUuid, item: { ...payload, client_uuid: clientUuid, submitted_at: at }, ...meta, status: "queued", error: null, created_at: at };
}

// ── sending (the shared offline queue, `utils/offlineQueue.ts`) ──

export interface AssessmentSyncApi {
  sync(items: AssessmentSyncItem[]): Promise<{ results: AssessmentSyncResult[] }>;
}

// ── one person's collector in one organization ──

export interface AssessmentCollectApi extends AssessmentSyncApi {
  rounds(): Promise<AssessmentRound[]>;
  /** The server's 'Shared device' answer; null when it is not known (offline, or no source to ask). */
  deviceShared(): Promise<boolean | null>;
}

/** The shared collector with the open rounds as its list (closed rounds are never offered). */
export function createAssessmentCollector(api: AssessmentCollectApi, ids: { userId: string; charityId: string }) {
  const collector = createOfflineCollector<AssessmentRound, AssessmentSyncItem, QueuedAssessment>(
    {
      list: async () => (await api.rounds()).filter((r) => r.status !== "closed"),
      deviceShared: () => api.deviceShared(),
      sync: (items) => api.sync(items),
    },
    assessmentDbName(ids.userId, ids.charityId),
    ASSESSMENT_SYNC_BATCH,
  );
  return { ...collector, rounds: collector.list };
}

export type AssessmentCollector = ReturnType<typeof createAssessmentCollector>;
