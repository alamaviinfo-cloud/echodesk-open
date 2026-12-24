import type { ResponseIn, SyncResult } from "~/types/surveys";
import type { QueuedMedia, QueuedResponse } from "~/utils/surveys/surveyDb";

/** The two calls that empty the device queue (`useApi` in the app, a fake in tests). */
export interface SurveySyncApi {
  uploadMedia(surveyId: string, media: QueuedMedia): Promise<{ media_id: string }>;
  sync(responses: (ResponseIn & { survey_id: string })[]): Promise<{ results: SyncResult[] }>;
}

export interface SyncReport {
  sent: number;
  rejected: number;
  /** A network error, a 5xx or a 429: what is left stays queued and is tried again later (backoff). */
  transient: boolean;
  /** Error code of the last failed request (shown under the queue). */
  error: string | null;
}

export const SYNC_BATCH = 50;
const BACKOFF_START_MS = 2000;
const BACKOFF_MAX_MS = 60_000;

/** 2 s, 4 s, 8 s … at most 60 s between automatic tries. */
export const backoffDelay = (failures: number) => Math.min(BACKOFF_MAX_MS, BACKOFF_START_MS * 2 ** Math.max(0, failures - 1));

const statusOf = (err: unknown) => (err && typeof err === "object" ? Number((err as { status?: unknown }).status) || 0 : 0);
const codeOf = (err: unknown) => (err && typeof err === "object" && typeof (err as { detail?: unknown }).detail === "string" ? (err as { detail: string }).detail : "errors.network");

/** Kept for a later try: no answer at all, a server error or "too many requests". */
export const isTransient = (err: unknown) => {
  const status = statusOf(err);
  return !status || status >= 500 || status === 429 || status === 408;
};

/** What the server receives: the stored answers plus `{media_id}` for each uploaded photo or signature. */
export function outgoing(entry: QueuedResponse): ResponseIn & { survey_id: string } {
  const answers = { ...entry.response.answers };
  for (const media of entry.media) if (media.media_id) answers[media.question_key] = { media_id: media.media_id };
  return { ...entry.response, answers, survey_id: entry.survey_id };
}

export interface SyncHooks {
  /** The entry changed (an uploaded media id, a refusal): store it again. */
  save(entry: QueuedResponse): Promise<void>;
  /** The server has it ("created" or "duplicate"): it leaves the device. */
  drop(clientUuid: string): Promise<void>;
}

async function uploadMedia(entry: QueuedResponse, api: SurveySyncApi, hooks: SyncHooks): Promise<"ok" | "failed" | "transient"> {
  for (const media of entry.media) {
    if (media.media_id) continue;
    try {
      // Retries reuse the same client_media_id: the server answers the id it already gave.
      media.media_id = (await api.uploadMedia(entry.survey_id, media)).media_id;
      await hooks.save(entry);
    } catch (err) {
      if (isTransient(err)) return "transient";
      Object.assign(entry, { status: "failed", error: codeOf(err), question_key: media.question_key });
      await hooks.save(entry);
      return "failed";
    }
  }
  return "ok";
}

/**
 * Sends the queued responses: media first, then the responses in batches of at most 50. Each item stands on its
 * own: "created" and "duplicate" leave the device, "rejected" stays as failed with its error (the person edits or
 * deletes it), anything transient stays queued. Never edits a response the server already has.
 */
export async function syncQueue(entries: QueuedResponse[], api: SurveySyncApi, hooks: SyncHooks): Promise<SyncReport> {
  const report: SyncReport = { sent: 0, rejected: 0, transient: false, error: null };
  const ready: QueuedResponse[] = [];
  for (const entry of entries.filter((e) => e.status === "queued")) {
    const media = await uploadMedia(entry, api, hooks);
    if (media === "transient") {
      report.transient = true;
      report.error = "errors.network";
      break;
    }
    if (media === "ok") ready.push(entry);
    else report.rejected += 1;
  }
  for (let start = 0; start < ready.length; start += SYNC_BATCH) {
    const batch = ready.slice(start, start + SYNC_BATCH);
    let results: SyncResult[];
    try {
      results = (await api.sync(batch.map(outgoing))).results;
    } catch (err) {
      // A refusal of the whole batch names no item: keep everything queued and try again later.
      report.transient = true;
      report.error = codeOf(err);
      break;
    }
    const byUuid = new Map(results.map((r) => [r.client_uuid, r]));
    for (const entry of batch) {
      const result = byUuid.get(entry.client_uuid);
      if (!result) continue;
      if (result.status === "rejected") {
        if (result.error === "error.surveys.media_missing") {
          // The upload is gone on the server (an old unused upload is deleted): "Tekrar dene" uploads it again with
          // the same client_media_id.
          for (const media of entry.media) if (media.question_key === result.question_key) media.media_id = null;
        }
        Object.assign(entry, { status: "failed", error: result.error ?? "errors.generic", question_key: result.question_key });
        await hooks.save(entry);
        report.rejected += 1;
      } else {
        await hooks.drop(entry.client_uuid);
        report.sent += 1;
      }
    }
  }
  return report;
}

/** A v4 uuid (the idempotency key of a response or a media file). */
export function newUuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = Array.from({ length: 16 }, () => Math.floor(Math.random() * 256));
  bytes[6] = (bytes[6]! & 0x0f) | 0x40;
  bytes[8] = (bytes[8]! & 0x3f) | 0x80;
  const hex = bytes.map((b) => b.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
