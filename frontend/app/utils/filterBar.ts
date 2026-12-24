import type { StatusFamily } from "~/utils/status";

/**
 * The filter model of `UiFilterBar`: flat, so it maps one-to-one onto the URL query.
 * Empty values are left out, never stored as "" or [].
 */
export type FilterValue = string | string[];
export type FilterModel = Record<string, FilterValue>;

export interface FilterOption {
  value: string;
  label: string;
  /** Chips only: shows the status family's icon (a status filter). */
  family?: StatusFamily;
}

export type FilterDef =
  /**
   * `labelled`: the label stays visible above the box. Use it when the placeholder is a bare "Hepsi" that does not
   * say what the box filters (several yes/no boxes side by side).
   */
  | { type: "select"; key: string; label: string; options: FilterOption[]; placeholder?: string; labelled?: boolean }
  /**
   * `defaultValue`: the option that applies when none is chosen (the API's fallback); the glass design's segmented control shows it
   * chosen instead of a leading "All".
   */
  | { type: "chips"; key: string; label: string; options: FilterOption[]; multiple?: boolean; labelled?: boolean; defaultValue?: string }
  | { type: "dateRange"; label: string; fromKey: string; toKey: string }
  /**
   * Two boxes for one range (youngest and oldest age): one chip on wide screens ("Age: 7–12"), two labelled boxes in
   * the phone sheet. `placeholder` is the empty choice of both boxes.
   */
  | { type: "range"; label: string; minKey: string; maxKey: string; minLabel: string; maxLabel: string; options: FilterOption[]; placeholder?: string };

/** The model keys one filter writes. */
export function filterDefKeys(def: FilterDef): string[] {
  if (def.type === "dateRange") return [def.fromKey, def.toKey];
  if (def.type === "range") return [def.minKey, def.maxKey];
  return [def.key];
}

/** The key a filter is listed under (v-for keys, test ids). */
export function filterDefId(def: FilterDef): string {
  return filterDefKeys(def)[0]!;
}

export function isEmptyValue(value: FilterValue | null | undefined): boolean {
  return value === undefined || value === null || value === "" || (Array.isArray(value) && value.length === 0);
}

/** A copy of the model with one key set, or removed when the value is empty. */
export function withValue(model: FilterModel, key: string, value: FilterValue | null | undefined): FilterModel {
  const next = { ...model };
  if (isEmptyValue(value)) delete next[key];
  else next[key] = value as FilterValue;
  return next;
}

/** A copy of the model without the given keys ("Clear"). */
export function withoutKeys(model: FilterModel, keys: readonly string[]): FilterModel {
  const next = { ...model };
  for (const key of keys) delete next[key];
  return next;
}

/** How many declarative filters are set (a date range counts once; the search does not count). */
export function activeFilterCount(defs: readonly FilterDef[], model: FilterModel): number {
  return defs.filter((def) => filterDefKeys(def).some((key) => !isEmptyValue(model[key]))).length;
}

/** A chip click: a single chip toggles between itself and nothing, a multiple one adds or removes itself. */
export function toggleChip(current: FilterValue | undefined, value: string, multiple: boolean): FilterValue | undefined {
  const list = Array.isArray(current) ? current : current ? [current] : [];
  if (!multiple) return list.includes(value) ? undefined : value;
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

/** The glass design draws a single-choice chip filter with a few options as one segmented control (wide screens only). */
export const SEGMENT_MAX_OPTIONS = 6;
export function segmentedChips(def: FilterDef): boolean {
  return def.type === "chips" && !def.multiple && def.options.length > 0 && def.options.length <= SEGMENT_MAX_OPTIONS;
}

/**
 * Wide screens: a chip group after the first one (the status chips stay in sight) with more than this many options
 * folds into one dropdown chip, so the filters stay on one line.
 */
export const CHIP_GROUP_MAX_OPTIONS = 4;
export function chipGroupAsMenu(defs: readonly FilterDef[], def: FilterDef): boolean {
  if (def.type !== "chips" || def.options.length <= CHIP_GROUP_MAX_OPTIONS) return false;
  return defs.find((d) => d.type === "chips") !== def;
}

/** The values set for a filter, as a list (a single value or several chips). */
export function valueList(value: FilterValue | undefined): string[] {
  if (Array.isArray(value)) return value;
  return value ? [value] : [];
}

export function chipOn(current: FilterValue | undefined, value: string): boolean {
  return Array.isArray(current) ? current.includes(value) : current === value;
}

/** A filter chip without the glass design (the glass design draws `cam-chip`): pressed = brand soft. */
export const FILTER_CHIP_CLASS = "inline-flex min-h-9 items-center gap-v2-4 rounded-full border px-v2-12 text-v2-body-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:min-h-11";
export const FILTER_CHIP_ON = "border-v2-brand bg-v2-brand-soft text-v2-brand-text";
export const FILTER_CHIP_OFF = "border-v2-border bg-v2-surface text-v2-text hover:bg-v2-subtle";
