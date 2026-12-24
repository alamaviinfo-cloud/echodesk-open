import type { LocationQuery, LocationQueryRaw } from "vue-router";
import type { ChangeEntry, ChangeSource, FieldChange, HistoryFilterValues, HistoryQuery, HistoryStep } from "~/types/history";
import { humanizeField } from "~/utils/fieldLabel";
import { isLongText } from "~/utils/textDiff";

type Translate = (key: string) => string;
type Exists = (key: string) => boolean;

export const HISTORY_MODULES = ["beneficiaries", "surveys", "applications", "volunteers", "tasks", "files", "autonotify", "settings"] as const;
export const HISTORY_SOURCES = ["user", "import", "system", "revert"] as const;
export const HISTORY_ACTIONS = ["create", "update", "delete", "restore"] as const;

/** Records with their own history, and the permission that opens it without `history.view_all` (mirrors the backend). */
export const ROOT_VIEW_PERMISSION: Record<string, string> = {
  "volunteers.Volunteer": "volunteers.view",
  "teams.Team": "teams.view",
  "beneficiaries.Beneficiary": "beneficiaries.view",
  "beneficiaries.BeneficiaryHousehold": "beneficiaries.view",
  "tasks.Task": "tasks.view",
  "tasks.TaskBoard": "tasks.view",
  "files.CharityFile": "files.view",
  "surveys.Survey": "surveys.view",
};

export function canViewRecordHistory(rootModel: string, has: (codename: string) => boolean): boolean {
  if (has("history.view_all")) return true;
  const codename = ROOT_VIEW_PERMISSION[rootModel];
  return !!codename && has(codename);
}

const RECORD_PAGES: Record<string, string> = {
  "volunteers.Volunteer": "/volunteers",
  "beneficiaries.Beneficiary": "/beneficiaries",
  "beneficiaries.BeneficiaryHousehold": "/beneficiaries/households",
  "surveys.Survey": "/surveys",
};

/** The page a record opens on, when it has one of its own. */
export function recordRoute(model: string, id: string): string | null {
  const base = RECORD_PAGES[model];
  return base && id ? `${base}/${id}` : null;
}

/** Consecutive entries of the same request become one step ("undo all" works per step). */
export function groupSteps(entries: ChangeEntry[]): HistoryStep[] {
  const steps: HistoryStep[] = [];
  for (const entry of entries) {
    const last = steps[steps.length - 1];
    if (last && last.requestId === entry.request_id) last.entries.push(entry);
    else steps.push({ key: entry.id, requestId: entry.request_id, entries: [entry], revertable: [] });
  }
  for (const step of steps) step.revertable = step.entries.filter((entry) => entry.can_revert);
  return steps;
}

// ── Values ──

export interface ValueFormat {
  t: Translate;
  date: (iso: string) => string;
  dateTime: (iso: string) => string;
  /** A stored hour ("19:00:00") as people write it; without it "19:00". */
  time?: (value: string) => string;
  /** A stored decimal ("1.00") as a local number ("1"); without it the raw string shows. */
  number?: (value: number) => string;
  /** With `te` and the entry's model, a choice value ("food_parcel") shows its label. */
  te?: Exists;
  model?: string;
}

/**
 * Translation keys of stored choice values, tried in order: `history.values.<Model>.<field>.<value>`, then a
 * field's own shared label set (aid types are named in one place for the whole beneficiaries module).
 */
const SHARED_CHOICES: Record<string, (value: string) => string> = {
  aid_type: (value) => `beneficiaries.aid_${value}`,
};

function choiceLabel(value: string, field: string, fmt: ValueFormat): string | null {
  if (!fmt.te || !/^[a-z0-9][a-z0-9_]*$/.test(value)) return null;
  const keys = [fmt.model ? `history.values.${fmt.model.replace(".", "_")}.${field}.${value}` : "", SHARED_CHOICES[field]?.(value) ?? ""];
  const key = keys.find((candidate) => candidate && fmt.te!(candidate));
  return key ? fmt.t(key) : null;
}

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const TIME = /^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?$/;
const DECIMAL = /^-?\d+\.\d+$/;
const DATE_TIME = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/;
const SUMMARY_LENGTH = 120;

function truncate(text: string): string {
  return text.length > SUMMARY_LENGTH ? `${text.slice(0, SUMMARY_LENGTH - 1)}…` : text;
}

function isBlank(value: unknown): boolean {
  if (value === null || value === undefined || value === "") return true;
  if (Array.isArray(value)) return value.length === 0;
  return typeof value === "object" && Object.keys(value as object).length === 0;
}

function scalar(value: unknown, fmt: ValueFormat): string {
  if (isBlank(value)) return "—";
  if (typeof value === "boolean") return fmt.t(value ? "common.yes" : "common.no");
  if (typeof value === "string") {
    if (DATE.test(value)) return fmt.date(value);
    if (TIME.test(value)) return fmt.time ? fmt.time(value) : value.slice(0, 5);
    if (fmt.number && DECIMAL.test(value)) return fmt.number(Number(value));
    return DATE_TIME.test(value) ? fmt.dateTime(value) : value;
  }
  if (Array.isArray(value)) return `[${value.length}]`;
  if (typeof value === "object") return "{…}";
  return String(value);
}

/** A stored value as display text: "—" when empty, Yes/No, local dates, lists and objects summarized. */
export function formatValue(value: unknown, fmt: ValueFormat): string {
  if (isBlank(value)) return "—";
  if (Array.isArray(value)) return truncate(value.map((item) => scalar(item, fmt)).join(", "));
  if (typeof value === "object" && value !== null) {
    return truncate(Object.entries(value).map(([key, item]) => `${key}: ${scalar(item, fmt)}`).join(", "));
  }
  return scalar(value, fmt);
}

/**
 * Both sides of a field change; a foreign key shows the linked records' names, not their ids.
 * The backend sends "" as the name when the linked record no longer exists (null for plain fields).
 */
export function changeSides(change: FieldChange, fmt: ValueFormat): { old: string; new: string; long: boolean } {
  const side = (value: unknown, label?: string | null) => {
    const choice = typeof value === "string" || typeof value === "number" ? choiceLabel(String(value), change.field, fmt) : null;
    if (choice) return choice;
    // A list of choices shows each by its label.
    if (Array.isArray(value)) {
      return formatValue(value.map((item) => (typeof item === "string" && choiceLabel(item, change.field, fmt)) || item), fmt);
    }
    if (isBlank(value) || label === null || label === undefined) return formatValue(value, fmt);
    return label || fmt.t("history.goneRecord");
  };
  return {
    old: side(change.old, change.old_label),
    new: side(change.new, change.new_label),
    long: isLongText(change.old) || isLongText(change.new),
  };
}

// ── Labels ──

/** An entry with the aid type borrowed from another entry of the same record. */
export type NamedEntry = ChangeEntry & { name_hint?: string };

/** A distribution has no name field: its aid type ("food_parcel") names it when one of its changes carries it. */
function aidValue(entry: ChangeEntry): string {
  const aid = entry.changes.find((change) => change.field === "aid_type");
  if (!aid) return "";
  return typeof aid.new === "string" ? aid.new : typeof aid.old === "string" ? aid.old : "";
}

/**
 * Entries of an unnamed record that do not carry its aid type (a signature added later) borrow it from another
 * entry of the same record on screen, so the row reads "Food parcel" rather than "(no name)".
 */
export function shareRecordNames(entries: ChangeEntry[]): NamedEntry[] {
  const key = (entry: ChangeEntry) => `${entry.model}:${entry.object_id}`;
  const known = new Map<string, string>();
  for (const entry of entries) {
    const aid = entry.object_repr ? "" : aidValue(entry);
    if (aid && !known.has(key(entry))) known.set(key(entry), aid);
  }
  return entries.map((entry) => {
    if (entry.object_repr || aidValue(entry)) return entry;
    const aid = known.get(key(entry));
    return aid ? { ...entry, name_hint: aid } : entry;
  });
}

/**
 * The record's name in a history row. A distribution, which has no name field, is named by its aid type
 * ("Food parcel"), so an ordinary hand-over never reads "(no name)".
 */
export function entryName(entry: NamedEntry, t: Translate, te: Exists): string {
  if (entry.object_repr) return entry.object_repr;
  const value = aidValue(entry) || entry.name_hint || "";
  const label = value ? choiceLabel(value, "aid_type", { t, te, date: String, dateTime: String }) : null;
  return label || t("history.noName");
}

/** "VolunteerSkill" → "Volunteer skill" when no translation exists. */
export function humanizeModel(model: string): string {
  const name = model.split(".").pop() ?? model;
  const words = name.replace(/([a-z0-9])([A-Z])/g, "$1 $2").toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** A record type's name ("volunteers.VolunteerSkill" → "Volunteer skill"). */
export function modelLabel(model: string, t: Translate, te: Exists): string {
  const key = `history.models.${model}`;
  return te(key) ? t(key) : humanizeModel(model);
}

export function actorName(entry: ChangeEntry, t: Translate): string {
  return entry.actor?.name || t("history.system");
}

export interface SourceBadge {
  label: string;
  detail: string;
  variant: "default" | "info" | "warning";
}

const SOURCE_VARIANTS: Record<ChangeSource, SourceBadge["variant"]> = {
  user: "default", import: "info", system: "default", revert: "warning",
};

/** What the entry's `label` means: a known in-app action. */
function labelDetail(entry: ChangeEntry, t: Translate, te: Exists): string {
  const label = entry.label;
  if (!label || entry.source === "revert" || label === entry.source) return "";
  const key = `history.labels.${label}`;
  return te(key) ? t(key) : "";
}

/** The badge beside who/when; plain user edits get none unless they came from a named action. */
export function sourceBadge(entry: ChangeEntry, t: Translate, te: Exists): SourceBadge | null {
  const detail = labelDetail(entry, t, te);
  if (entry.source === "user") return detail ? { label: detail, detail: "", variant: "default" } : null;
  return { label: t(`history.sources.${entry.source}`), detail, variant: SOURCE_VARIANTS[entry.source] ?? "default" };
}

// ── Page filters (URL query) ──

export const EMPTY_FILTERS: HistoryFilterValues = {
  module: "", source: "", action: "", actor: "", from: "", to: "", q: "", mine: false, request_id: "",
};
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function readFilters(query: LocationQuery): HistoryFilterValues {
  const pick = (key: string, allowed?: readonly string[]) => {
    const value = query[key];
    return typeof value === "string" && (!allowed || allowed.includes(value)) ? value : "";
  };
  const date = (key: string) => (DATE.test(pick(key)) ? pick(key) : "");
  return {
    module: pick("module", HISTORY_MODULES),
    source: pick("source", HISTORY_SOURCES),
    action: pick("action", HISTORY_ACTIONS),
    actor: pick("actor"),
    from: date("from"),
    to: date("to"),
    q: pick("q").trim(),
    mine: pick("mine") === "1",
    request_id: UUID.test(pick("request_id")) ? pick("request_id") : "",
  };
}

/** The URL query with these filters written in (empty ones dropped), other params kept. */
export function writeFilters(query: LocationQuery, filters: HistoryFilterValues): LocationQueryRaw {
  const next: LocationQueryRaw = { ...query };
  const values: Record<string, string> = { ...filters, mine: filters.mine ? "1" : "" };
  for (const [key, value] of Object.entries(values)) {
    if (value) next[key] = value;
    else delete next[key];
  }
  return next;
}

/** Without `history.view_all` the list is always "my changes" (and the person filter doesn't apply). */
export function filtersToQuery(filters: HistoryFilterValues, seesAll: boolean): HistoryQuery {
  const mine = !seesAll || filters.mine;
  const query: HistoryQuery = {
    mine, module: filters.module, source: filters.source, action: filters.action,
    actor_id: mine ? "" : filters.actor, date_from: filters.from, date_to: filters.to, q: filters.q,
    request_id: filters.request_id,
  };
  return Object.fromEntries(Object.entries(query).filter(([, value]) => value)) as HistoryQuery;
}

/** Search or filters narrow the list ("my changes" is a view, not a filter). */
export function hasActiveFilters(filters: HistoryFilterValues, seesAll: boolean): boolean {
  const { mine, actor, ...rest } = filters;
  return Object.values(rest).some(Boolean) || (seesAll && !mine && !!actor);
}

export function historyQueryString(query: HistoryQuery & { limit?: number; offset?: number }): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "" && value !== false) params.set(key, String(value));
  }
  return params.toString();
}
