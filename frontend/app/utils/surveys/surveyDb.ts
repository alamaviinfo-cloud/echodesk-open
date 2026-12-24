import type { IDBPDatabase } from "idb";
import type { CollectSurvey, LocalizedText, ResponseIn, SurveyLang } from "~/types/surveys";
import { onSharedDeviceChange, settleWithin, sharedDevice } from "~/utils/deviceStorage";

/**
 * The surveys' offline copy: one IndexedDB database per person and
 * organization, `echodesk-survey:<user>:<charity>`, holding the definitions of the surveys I may fill
 * (`surveys`, so a form opens with no network) and the responses not sent yet with their photos and signatures
 * (`outbox`). It is written only when the server said this is not a shared device (`/surveys/mine`
 * `device.shared === false`) and the person's 'Shared device' is not on; turning that on, a shared answer and every
 * sign-out delete every such database (`wipeSurveyDbs`, called from `useAuth`'s local clear). An organization
 * switch keeps them: a response belongs to its organization and goes out when I'm back there.
 *
 * `useAuth` imports this file on every page, so it stays small and loads `idb` only when a database is opened.
 */

export const SURVEY_DB_PREFIX = "echodesk-survey";
const VERSION = 1;
const WAIT_MS = 2000;
const META_KEY = "meta";

export const surveyDbName = (userId: string, charityId: string) => `${SURVEY_DB_PREFIX}:${userId}:${charityId}`;
const userOf = (name: string) => name.split(":")[1] ?? "";
const available = () => typeof indexedDB !== "undefined";

export interface QueuedMedia {
  question_key: string;
  client_media_id: string;
  media_id: string | null;
  name: string;
  type: string;
  /** The bytes (an ArrayBuffer stores everywhere, a Blob not on every browser). */
  data: ArrayBuffer;
}

export interface QueuedResponse {
  client_uuid: string;
  survey_id: string;
  survey_title: LocalizedText;
  default_language: SurveyLang;
  /** What is sent; photo and signature answers are added from `media` once uploaded. */
  response: ResponseIn;
  media: QueuedMedia[];
  status: "queued" | "failed";
  error: string | null;
  question_key: string | null;
  created_at: string;
}

/** Where a person's surveys and unsent responses live: IndexedDB or (shared device) this tab's memory. */
export interface SurveyStore {
  readonly persistent: boolean;
  surveys(): Promise<CollectSurvey[]>;
  saveSurveys(list: CollectSurvey[]): Promise<void>;
  outbox(): Promise<QueuedResponse[]>;
  put(entry: QueuedResponse): Promise<void>;
  remove(clientUuid: string): Promise<void>;
}

export function memorySurveyStore(): SurveyStore {
  let cached: CollectSurvey[] = [];
  const entries = new Map<string, QueuedResponse>();
  return {
    persistent: false,
    surveys: async () => cached,
    saveSurveys: async (list) => void (cached = list),
    outbox: async () => [...entries.values()],
    put: async (entry) => void entries.set(entry.client_uuid, entry),
    remove: async (uuid) => void entries.delete(uuid),
  };
}

/**
 * May this device keep survey content? Never while 'Shared device' is on; otherwise when the server just said
 * it is not shared, or — offline, the server unknown — when this person's database already exists (only a
 * not-shared device ever writes one: `markNotShared`).
 */
export function mayStoreSurveys(serverShared: boolean | null, databaseKnown: boolean): boolean {
  if (!available() || sharedDevice() === true) return false;
  return serverShared === false || (serverShared === null && databaseKnown);
}

const open = new Map<string, Promise<IDBPDatabase>>();
let wiping: Promise<void> = Promise.resolve();
const pruned = new Set<string>();

export async function surveyDbExists(name: string): Promise<boolean> {
  if (!available()) return false;
  if (open.has(name)) return true;
  if (typeof indexedDB.databases !== "function") return false;
  try {
    return (await indexedDB.databases()).some((d) => d.name === name);
  } catch {
    return false;
  }
}

/** Another person's survey databases never stay on this device: the first one I open removes them. */
function pruneOtherPeople(name: string) {
  const me = userOf(name);
  if (!me || pruned.has(me) || !available() || typeof indexedDB.databases !== "function") return;
  pruned.add(me);
  void (async () => {
    try {
      const others = (await indexedDB.databases()).map((d) => d.name ?? "").filter((n) => n.startsWith(`${SURVEY_DB_PREFIX}:`) && userOf(n) !== me);
      if (!others.length) return;
      const { deleteDB } = await import("idb");
      await Promise.all(others.map((n) => settleWithin(deleteDB(n), WAIT_MS, undefined)));
    } catch {
      // Storage blocked: nothing to remove.
    }
  })();
}

/** Opens (once per tab) a database of this family; household assessments keep their own (`utils/assessments/queue.ts`). */
export function openSurveyDb(name: string): Promise<IDBPDatabase> {
  let db = open.get(name);
  if (!db) {
    pruneOtherPeople(name);
    db = settleWithin(wiping, WAIT_MS, undefined).then(() => import("idb")).then(({ openDB }) =>
      openDB(name, VERSION, {
        upgrade(database) {
          database.createObjectStore("surveys");
          database.createObjectStore("outbox");
          database.createObjectStore("meta");
        },
        // Another tab deletes it (a wipe): let go at once so the delete is not blocked.
        blocking: () => void closeSurveyDb(name),
        terminated: () => void open.delete(name),
      }));
    open.set(name, db);
    db.catch(() => open.get(name) === db && open.delete(name));
  }
  return db;
}

async function closeSurveyDb(name: string): Promise<void> {
  const db = open.get(name);
  open.delete(name);
  try {
    (await settleWithin<IDBPDatabase | undefined>(db ?? Promise.resolve(undefined), WAIT_MS, undefined))?.close();
  } catch {
    // It never opened.
  }
}

/** The person's database as a store; every write first checks that storing is still allowed. */
export function idbSurveyStore(name: string): SurveyStore {
  const db = () => openSurveyDb(name);
  const allowed = () => sharedDevice() !== true;
  return {
    persistent: true,
    async surveys() {
      const database = await db();
      return (await database.getAll("surveys")) as CollectSurvey[];
    },
    async saveSurveys(list) {
      if (!allowed()) return;
      const database = await db();
      const tx = database.transaction(["surveys", "meta"], "readwrite");
      const store = tx.objectStore("surveys");
      await Promise.all([store.clear(), ...list.map((s) => store.put(s, s.id)), tx.objectStore("meta").put({ shared: false }, META_KEY), tx.done]);
    },
    async outbox() {
      const database = await db();
      return (await database.getAll("outbox")) as QueuedResponse[];
    },
    async put(entry) {
      if (!allowed()) throw new Error("survey-store-shared");
      const database = await db();
      await database.put("outbox", entry, entry.client_uuid);
    },
    async remove(uuid) {
      const database = await db();
      await database.delete("outbox", uuid);
    },
  };
}

const wipeListeners = new Set<() => void>();
export function onSurveyDbsWiped(listener: () => void): () => void {
  wipeListeners.add(listener);
  return () => wipeListeners.delete(listener);
}

/** A database holding unsent responses keeps only them (and their "not shared" mark); one without is deleted. */
async function keepOnlyUnsent(name: string, deleteDB: (name: string) => Promise<void>): Promise<void> {
  const { openDB } = await import("idb");
  const database = await openDB(name);
  let unsent = 0;
  try {
    unsent = database.objectStoreNames.contains("outbox") ? await database.count("outbox") : 0;
    if (unsent && database.objectStoreNames.contains("surveys")) await database.clear("surveys");
  } finally {
    database.close();
  }
  if (!unsent) await deleteDB(name);
}

/**
 * Deletes the survey databases on this device. A deliberate sign-out and 'Shared device' on delete everything
 * (definitions and unsent responses of every person and organization). An involuntary end of the session (an
 * expired or revoked refresh, a sign-out in another tab) passes `keepUnsent`: the cached definitions go but unsent
 * field responses stay, and are sent when the same person signs in again (`pruneOtherPeople` deletes them if
 * someone else does). Bounded: a delete blocked by a frozen tab never holds anyone up.
 */
export function wipeSurveyDbs(options: { keepUnsent?: boolean } = {}): Promise<void> {
  const run = wiping.then(async () => {
    if (!available()) return;
    const names = [...open.keys()];
    await Promise.all(names.map((name) => closeSurveyDb(name)));
    try {
      const listed = typeof indexedDB.databases === "function" ? (await indexedDB.databases()).map((d) => d.name ?? "") : [];
      const targets = [...new Set([...listed, ...names])].filter((name) => name.startsWith(`${SURVEY_DB_PREFIX}:`));
      if (!targets.length) return;
      const { deleteDB } = await import("idb");
      await Promise.all(targets.map((name) => (options.keepUnsent ? keepOnlyUnsent(name, deleteDB) : deleteDB(name))));
    } catch {
      // Storage blocked (private browsing): nothing was stored either.
    }
  });
  wiping = settleWithin(run.catch(() => {}), WAIT_MS, undefined);
  void wiping.then(() => {
    for (const listener of [...wipeListeners]) listener();
  });
  return wiping;
}

// 'Shared device' switched on (the row the server reads): nothing may stay.
onSharedDeviceChange((value) => {
  if (value === true) void wipeSurveyDbs();
});
