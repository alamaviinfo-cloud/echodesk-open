import { computed, ref, type Ref } from "vue";
import { settleWithin, sharedDevice } from "~/utils/deviceStorage";
import { mayStoreSurveys, onSurveyDbsWiped, openSurveyDb, surveyDbExists, wipeSurveyDbs } from "~/utils/surveys/surveyDb";
import { backoffDelay, isTransient } from "~/utils/surveys/sync";

/**
 * The phone's offline queue, shared by the field forms that work without network (household assessments, orphan
 * visits). One IndexedDB database per person, organization and form, named under the survey prefix
 * (`surveyDbName(...)` + `:<form>`), so the survey wipe on sign-out and 'Shared device' (`wipeSurveyDbs`), its
 * keep-unsent variant and its pruning of other people's databases cover it with no code of their own. Stores: `surveys` holds the cached list the form picks from (keyed by `id`), `outbox` the
 * entries not sent yet, `meta` the "not shared" mark. Written only when storing is allowed (`mayStoreSurveys`);
 * otherwise the queue is this tab's.
 */

const READ_WAIT_MS = 1500;

/** One filled form waiting on the device; `client_uuid` is kept across retries (the server answers a repeat as the first). */
export interface QueueEntry<Item> {
  client_uuid: string;
  item: Item;
  status: "queued" | "failed";
  error: string | null;
  created_at: string;
}

/** What the queue panel (`AssessmentQueuePanel`) shows of an entry: a title line and a second line. */
export interface QueuePanelEntry {
  client_uuid: string;
  status: "queued" | "failed";
  error: string | null;
  created_at: string;
  household_label: string;
  round_name: string;
}

/** One item's answer: "retry" = the server could not take it just now (keep it queued). */
export interface QueueResult {
  client_uuid: string | null;
  status: "created" | "duplicate" | "rejected" | "retry";
  error?: string;
}

export interface OfflineStore<Row, Entry> {
  readonly persistent: boolean;
  list(): Promise<Row[]>;
  saveList(list: Row[]): Promise<void>;
  outbox(): Promise<Entry[]>;
  put(entry: Entry): Promise<void>;
  remove(clientUuid: string): Promise<void>;
}

export function memoryOfflineStore<Row, Entry extends { client_uuid: string }>(): OfflineStore<Row, Entry> {
  let cached: Row[] = [];
  const entries = new Map<string, Entry>();
  return {
    persistent: false,
    list: async () => cached,
    saveList: async (list) => void (cached = list),
    outbox: async () => [...entries.values()],
    put: async (entry) => void entries.set(entry.client_uuid, entry),
    remove: async (uuid) => void entries.delete(uuid),
  };
}

/**
 * `stored` is what the device keeps of each cached row (default: the row as it is). A form whose list names people keeps
 * less on the device than it shows on screen: the orphan visit form keeps no child's name (`storedVisitFile`).
 */
export function idbOfflineStore<Row extends { id: string }, Entry extends { client_uuid: string }>(
  name: string,
  stored: (row: Row) => Row = (row) => row,
): OfflineStore<Row, Entry> {
  const db = () => openSurveyDb(name);
  const allowed = () => sharedDevice() !== true;
  return {
    persistent: true,
    async list() {
      return (await (await db()).getAll("surveys")) as Row[];
    },
    async saveList(list) {
      if (!allowed()) return;
      const tx = (await db()).transaction(["surveys", "meta"], "readwrite");
      const store = tx.objectStore("surveys");
      await Promise.all([store.clear(), ...list.map((r) => store.put(stored(r), r.id)), tx.objectStore("meta").put({ shared: false }, "meta"), tx.done]);
    },
    async outbox() {
      return (await (await db()).getAll("outbox")) as Entry[];
    },
    async put(entry) {
      if (!allowed()) throw new Error("offline-store-shared");
      await (await db()).put("outbox", entry, entry.client_uuid);
    },
    async remove(uuid) {
      await (await db()).delete("outbox", uuid);
    },
  };
}

// ── sending ──

export interface OfflineSyncApi<Item> {
  sync(items: Item[]): Promise<{ results: QueueResult[] }>;
}

export interface OfflineSyncHooks<Entry> {
  save(entry: Entry): Promise<void>;
  drop(clientUuid: string): Promise<void>;
}

export interface OfflineSyncReport {
  sent: number;
  rejected: number;
  transient: boolean;
  error: string | null;
}

export const errorCodeOf = (err: unknown) => {
  const detail = err && typeof err === "object" ? (err as { detail?: unknown }).detail : null;
  return typeof detail === "string" ? detail : "errors.generic";
};

/**
 * Sends the queued entries in batches. Each item stands on its own: "created" and "duplicate" (the same
 * `client_uuid` arrived before) leave the device, "rejected" stays as failed with its error code, "retry" (the server
 * could not take that one just now) stays queued and is tried again with the backoff. No answer, a 5xx, 408 or 429
 * keeps everything queued for a later try (backoff); any other refusal of a whole batch (a lost permission) marks that
 * batch failed with its code, so the person sees why.
 */
export async function syncOfflineQueue<Item, Entry extends QueueEntry<Item>>(
  entries: Entry[],
  api: OfflineSyncApi<Item>,
  hooks: OfflineSyncHooks<Entry>,
  batchSize: number,
): Promise<OfflineSyncReport> {
  const report: OfflineSyncReport = { sent: 0, rejected: 0, transient: false, error: null };
  const queued = entries.filter((e) => e.status === "queued");
  for (let start = 0; start < queued.length; start += batchSize) {
    const batch = queued.slice(start, start + batchSize);
    let results: QueueResult[];
    try {
      results = (await api.sync(batch.map((e) => e.item))).results;
    } catch (err) {
      if (isTransient(err)) {
        report.transient = true;
        report.error = (err as { status?: number })?.status ? errorCodeOf(err) : "errors.network";
        break;
      }
      report.error = errorCodeOf(err);
      for (const entry of batch) {
        Object.assign(entry, { status: "failed", error: report.error });
        await hooks.save(entry);
        report.rejected += 1;
      }
      continue;
    }
    const byUuid = new Map(results.map((r) => [r.client_uuid, r]));
    for (const entry of batch) {
      const result = byUuid.get(entry.client_uuid);
      if (!result) continue;
      if (result.status === "rejected") {
        Object.assign(entry, { status: "failed", error: result.error ?? "errors.generic" });
        await hooks.save(entry);
        report.rejected += 1;
      } else if (result.status === "retry") {
        report.transient = true;
        report.error = result.error ?? "errors.generic";
      } else {
        await hooks.drop(entry.client_uuid);
        report.sent += 1;
      }
    }
  }
  return report;
}

// ── one person's collector in one organization ──

export interface OfflineCollectApi<Row, Item> extends OfflineSyncApi<Item> {
  /** The list the form picks from (cached on the device for offline use). */
  list(): Promise<Row[]>;
  /** The server's 'Shared device' answer; null when it is not known (offline, or no source to ask). */
  deviceShared(): Promise<boolean | null>;
}

export interface OfflineCollectorOptions<Row> {
  /** What the device keeps of each row of the cached list (see `idbOfflineStore`); the screen keeps the whole row. */
  stored?: (row: Row) => Row;
}

export function createOfflineCollector<Row extends { id: string }, Item, Entry extends QueueEntry<Item>>(
  api: OfflineCollectApi<Row, Item>,
  name: string,
  batchSize: number,
  options: OfflineCollectorOptions<Row> = {},
) {
  const deviceStore = () => idbOfflineStore<Row, Entry>(name, options.stored);
  const list = ref<Row[]>([]) as Ref<Row[]>;
  const entries = ref<Entry[]>([]) as Ref<Entry[]>;
  const persistent = ref(false);
  const status = ref<"idle" | "loading" | "ready" | "error">("idle");
  const fromCache = ref(false);
  const syncing = ref(false);
  const lastError = ref<string | null>(null);
  let store: OfflineStore<Row, Entry> = memoryOfflineStore<Row, Entry>();
  let failures = 0;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let running: Promise<void> | null = null;
  let started: Promise<void> | null = null;

  const pending = computed(() => entries.value.filter((e) => e.status === "queued"));
  const failed = computed(() => entries.value.filter((e) => e.status === "failed"));

  async function switchStore(next: OfflineStore<Row, Entry>) {
    const keep = entries.value;
    store = next;
    persistent.value = next.persistent;
    for (const entry of keep) await settleWithin(store.put(entry).catch(() => {}), READ_WAIT_MS, undefined);
  }

  /** Reads the device copy (an offline reload keeps working when this person's database exists). */
  function start(): Promise<void> {
    started ??= (async () => {
      if (!mayStoreSurveys(null, await surveyDbExists(name))) return;
      store = deviceStore();
      persistent.value = true;
      try {
        entries.value = await settleWithin(store.outbox(), READ_WAIT_MS, []);
        if (!list.value.length) list.value = await settleWithin(store.list(), READ_WAIT_MS, []);
      } catch {
        // An unreadable copy is no copy.
      }
    })();
    return started;
  }

  async function refresh(): Promise<void> {
    await start();
    status.value = list.value.length ? "ready" : "loading";
    let fresh: Row[];
    try {
      fresh = await api.list();
    } catch {
      fromCache.value = list.value.length > 0;
      status.value = fromCache.value ? "ready" : "error";
      return;
    }
    list.value = fresh;
    fromCache.value = false;
    status.value = "ready";
    const shared = await api.deviceShared().catch(() => null);
    if (shared === true) {
      // A shared device keeps nothing: the databases go, unsent entries stay in this tab's memory.
      if (store.persistent) await switchStore(memoryOfflineStore<Row, Entry>());
      await wipeSurveyDbs();
    } else if (mayStoreSurveys(shared, store.persistent)) {
      if (!store.persistent) await switchStore(deviceStore());
      await settleWithin(store.saveList(fresh).catch(() => {}), READ_WAIT_MS, undefined);
    }
  }

  function toMemory() {
    if (!store.persistent) return;
    store = memoryOfflineStore<Row, Entry>();
    persistent.value = false;
    for (const entry of entries.value) void store.put(entry);
  }

  async function save(entry: Entry) {
    try {
      await settleWithin(store.put(entry), READ_WAIT_MS, undefined);
    } catch {
      toMemory();
      await store.put(entry);
    }
  }

  async function enqueue(entry: Entry): Promise<void> {
    entries.value = [...entries.value.filter((e) => e.client_uuid !== entry.client_uuid), entry];
    await save(entry);
  }

  async function remove(clientUuid: string): Promise<void> {
    entries.value = entries.value.filter((e) => e.client_uuid !== clientUuid);
    await settleWithin(store.remove(clientUuid).catch(() => {}), READ_WAIT_MS, undefined);
  }

  function schedule() {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      void sync();
    }, backoffDelay(failures));
  }

  /** Sends what is queued (one run at a time); `now` ("Send now") starts the backoff over. */
  function sync(now = false): Promise<void> {
    if (now) failures = 0;
    running ??= (async () => {
      syncing.value = true;
      try {
        if (store.persistent) entries.value = await settleWithin(store.outbox(), READ_WAIT_MS, entries.value);
        const report = await syncOfflineQueue<Item, Entry>(entries.value, api, {
          save: async (entry) => {
            entries.value = entries.value.map((e) => (e.client_uuid === entry.client_uuid ? { ...entry } : e));
            await save(entry);
          },
          drop: remove,
        }, batchSize);
        lastError.value = report.error;
        failures = report.transient ? failures + 1 : 0;
        if (report.transient) schedule();
      } finally {
        syncing.value = false;
        running = null;
      }
    })();
    return running;
  }

  const stopWipes = onSurveyDbsWiped(toMemory);

  function dispose() {
    if (timer) clearTimeout(timer);
    timer = null;
    stopWipes();
  }

  return {
    list, entries, pending, failed, persistent, status, fromCache, syncing, lastError,
    start, refresh, enqueue, remove, sync, toMemory, dispose,
  };
}

export type OfflineCollector<Row extends { id: string }, Item, Entry extends QueueEntry<Item>> = ReturnType<
  typeof createOfflineCollector<Row, Item, Entry>
>;
