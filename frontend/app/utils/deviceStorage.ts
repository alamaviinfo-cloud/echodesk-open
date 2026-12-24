/**
 * What may be kept on this device. The offline queues (household assessments, survey answers, child visits) store
 * people's data in IndexedDB so work survives a lost connection. On a device several people share that must not
 * happen: while "Shared device" is on, the queues stay in memory only and stored copies are deleted.
 *
 * Storage is an optimisation, never a dependency: every wait on IndexedDB is bounded (`settleWithin`), so a blocked
 * or hung open (another tab on an older version, WebKit after a resume) cannot stop the page or a save.
 */

const TIMED_OUT = Symbol("timed-out");
let warned = false;

/**
 * The promise's value, or `fallback` once `ms` have passed (logged once per tab): a hung IndexedDB call turns
 * into "nothing stored" instead of blocking whoever waits on it.
 */
export async function settleWithin<T>(promise: Promise<T>, ms: number, fallback: T): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<typeof TIMED_OUT>((resolve) => (timer = setTimeout(() => resolve(TIMED_OUT), ms)));
  try {
    const result = await Promise.race([promise, timeout]);
    if (result !== TIMED_OUT) return result;
    if (!warned) {
      warned = true;
      console.warn("[device] IndexedDB did not answer in time; continuing without the device copy");
    }
    return fallback;
  } finally {
    clearTimeout(timer);
  }
}

/** "Shared device" as the server says: null until it is known. */
let shared: boolean | null = null;
const listeners = new Set<(value: boolean | null) => void>();

/** Called with the server's answer (and null on sign-out). Listeners delete their stored copies when it turns on. */
export function setSharedDevice(value: boolean | null): void {
  if (value === shared) return;
  shared = value;
  for (const listener of [...listeners]) listener(value);
}

export function sharedDevice(): boolean | null {
  return shared;
}

export function onSharedDeviceChange(listener: (value: boolean | null) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
