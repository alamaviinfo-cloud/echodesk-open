import type { LocationQueryRaw } from "vue-router";
import { computed, ref, watch, type ComputedRef } from "vue";
import { RECORD_PANEL_PARAM, isRecordId, neighbourId, queryWithRecord, registerPanelParam, takeRecordLink, type RecordId } from "~/utils/recordPanel";
import { isClient } from "~/utils/env";

export interface RecordPanelOptions {
  /** Ids of the list already loaded, in screen order: ↑/↓ moves only between these (no other record is looked up). */
  ids: () => readonly RecordId[];
  /** Query parameter of the open record; default `item`. */
  param?: string;
}

export interface RecordPanel {
  /**
   * The open record's id from the address, `""` when the panel is closed — and also `""` for an id that is not an id,
   * or one that was opened in another charity (a switch, or Back to an entry of the charity before).
   */
  id: ComputedRef<string>;
  isOpen: ComputedRef<boolean>;
  prevId: ComputedRef<string | null>;
  nextId: ComputedRef<string | null>;
  /** Changes with every record and every charity: `UiDrawer` re-creates the panel body on it (privacy). */
  recordKey: ComputedRef<string>;
  /** Address of the list with `id` open (a real link: open in a new tab, copy, deep link). */
  hrefFor: (id: RecordId) => { path: string; query: LocationQueryRaw };
  /** Opens a record as a new history entry, so Back closes the panel. */
  open: (id: RecordId) => void;
  /** Moves to the neighbouring record of the loaded list, replacing the entry (Back still closes the panel). */
  step: (direction: -1 | 1) => void;
  close: () => void;
}

/**
 * "Detail in a panel": the open record lives in the address (`?item=<id>`), so a deep link opens
 * it and Back closes it. × / Esc go back when the panel was opened from this list (else they drop the parameter with
 * `replace`). It never loads anything
 * itself (`usePanelRecord` does, for the open record only).
 *
 * Tenant (privacy): `?item=` carries no charity, so the panel remembers the charity a record was opened in — in memory and
 * on its history entry. A charity switch, or Back to an entry written in another charity, closes the panel at once
 * (`id` turns `""` in the same tick, before any page reads it); Back also drops the parameter.
 */
export function useRecordPanel(options: RecordPanelOptions): RecordPanel {
  const param = options.param ?? RECORD_PANEL_PARAM;
  registerPanelParam(param);
  const route = useRoute();
  const router = useRouter();
  const charity = useCharity();
  const charityId = computed(() => charity.current.value?.id ?? "");

  const requested = computed(() => {
    const raw = route.query?.[param];
    return typeof raw === "string" && isRecordId(raw) ? raw : "";
  });
  // The charity the requested record belongs to; `id` is open only while it is the current one.
  const openedIn = ref("");
  const id = computed(() => (requested.value && openedIn.value === charityId.value ? requested.value : ""));
  const isOpen = computed(() => id.value !== "");
  const prevId = computed(() => (isOpen.value ? neighbourId(options.ids(), id.value, -1) : null));
  const nextId = computed(() => (isOpen.value ? neighbourId(options.ids(), id.value, 1) : null));
  const recordKey = computed(() => `${charityId.value}:${id.value}`);

  const target = (next: string) => ({ path: route.path, query: queryWithRecord(route.query ?? {}, param, next) });
  const hrefFor = (next: RecordId) => target(String(next));
  const drop = () => void router.replace(target(""));

  watch([requested, charityId], ([record, tenant], [recordBefore, tenantBefore]) => {
    if (!record) {
      openedIn.value = "";
      // A `replace` keeps the entry's state: an entry without a record must not keep the mark of the one it had.
      unmarkEntry();
      return;
    }
    // A `?charity=` link that named this record: it is that charity's, whatever the entry said before.
    const linked = takeRecordLink(tenant, route.path, param, record);
    if (record !== recordBefore) {
      if (linked) {
        adopt(tenant, record);
        return;
      }
      const owner = entryCharity(record);
      if (owner && tenant && owner !== tenant) {
        openedIn.value = FOREIGN;
        drop();
        return;
      }
      adopt(tenant, record);
      return;
    }
    // Same record, the charity changed: known for the first time (deep link before the session loaded), or switched —
    // then `id` is already "" (openedIn stays the old charity). No navigation here: a switch runs inside another
    // navigation (a `?charity=` link), and a second one started now could win its redirects.
    // The link's switch keeps the address as it was when it already held this id (no navigation follows).
    if (!tenantBefore || linked) adopt(tenant, record);
  }, { immediate: true, flush: "sync" });

  function adopt(tenant: string, record: string) {
    openedIn.value = tenant;
    markEntry(tenant, record);
  }

  function open(next: RecordId) {
    void router.push(target(String(next)));
  }

  function step(direction: -1 | 1) {
    const next = direction < 0 ? prevId.value : nextId.value;
    if (next) void router.replace(target(next));
  }

  /** The entry before this one is the same list without the panel: Back returns to it exactly. */
  function openedFromList(): boolean {
    if (!isClient) return false;
    const back = (window.history.state as { back?: unknown } | null)?.back;
    return typeof back === "string" && back === router.resolve(target("")).fullPath;
  }

  // Two closes before Back lands (Esc and × in one frame) must not go Back twice and leave the page.
  let backingOutOf = "";
  function close() {
    if (!isOpen.value || backingOutOf === id.value) return;
    if (openedFromList()) {
      backingOutOf = id.value;
      router.back();
    } else drop();
  }
  watch(requested, () => (backingOutOf = ""), { flush: "sync" });

  return { id, isOpen, prevId, nextId, recordKey, hrefFor, open, step, close };
}

/** Marks "no charity" as opposed to an entry written in a foreign one. */
const FOREIGN = "\u0000foreign";
const ENTRY_KEY = "panelRecord";

/** The charity an entry's record was opened in, read from the history entry (`charity:id`), if it is this record. */
function entryCharity(record: string): string {
  if (!isClient) return "";
  const stored = (window.history.state as Record<string, unknown> | null)?.[ENTRY_KEY];
  if (typeof stored !== "string") return "";
  const cut = stored.lastIndexOf(":");
  return stored.slice(cut + 1) === record ? stored.slice(0, cut) : "";
}

/** Drops the panel mark from the current history entry, keeping vue-router's own state. */
function unmarkEntry() {
  if (!isClient) return;
  const state = window.history.state as Record<string, unknown> | null;
  if (!state || !(ENTRY_KEY in state)) return;
  const { [ENTRY_KEY]: _dropped, ...rest } = state;
  window.history.replaceState(rest, "");
}

/** Writes the record's charity onto the current history entry, beside vue-router's own state (which it keeps). */
function markEntry(tenant: string, record: string) {
  if (!isClient || !tenant) return;
  window.history.replaceState({ ...(window.history.state ?? {}), [ENTRY_KEY]: `${tenant}:${record}` }, "");
}
