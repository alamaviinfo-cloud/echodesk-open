import type { NeedBucket, NeedFilterSummary, NeedKey } from "~/types/assessments";
import { NEED_KEYS } from "~/utils/assessments/choices";

/**
 * The needs map's arithmetic ("needs map"): progress against a round's target and the region / community
 * tables. Counts come from the server (`GET /assessments/needs`); nothing here adds people up across filters.
 */
export interface NeedProgress {
  count: number;
  target: number;
  /** 0–100, for the bar (a count over the target fills it). */
  percent: number;
  /** Still to reach; 0 when reached. */
  remaining: number;
  reached: boolean;
}

export function needProgress(card: Pick<NeedFilterSummary, "count" | "target">): NeedProgress | null {
  if (card.target === null || card.target === undefined || card.target <= 0) return null;
  const percent = Math.min(100, Math.round((card.count / card.target) * 100));
  return {
    count: card.count,
    target: card.target,
    percent,
    remaining: Math.max(0, card.target - card.count),
    reached: card.count >= card.target,
  };
}

/** A bucket's number in the filter's own unit (people for children, mothers, women; households otherwise). */
export const bucketCount = (bucket: NeedBucket, unit: NeedFilterSummary["unit"]) => (unit === "people" ? bucket.people : bucket.households);

export interface NeedMatrixRow {
  name: string;
  counts: Record<NeedKey, number>;
}

/**
 * Region (or community) × need: one row per name any filter has, a column per need in its own unit. Rows with the
 * most households first; the nameless bucket ("no region") last.
 */
export function needMatrix(filters: readonly NeedFilterSummary[], by: "by_region" | "by_community"): NeedMatrixRow[] {
  const rows = new Map<string, NeedMatrixRow>();
  const weight = new Map<string, number>();
  for (const filter of filters) {
    for (const bucket of filter[by]) {
      let row = rows.get(bucket.name);
      if (!row) {
        row = { name: bucket.name, counts: Object.fromEntries(NEED_KEYS.map((key) => [key, 0])) as Record<NeedKey, number> };
        rows.set(bucket.name, row);
      }
      row.counts[filter.key] = bucketCount(bucket, filter.unit);
      weight.set(bucket.name, (weight.get(bucket.name) ?? 0) + bucket.households);
    }
  }
  return [...rows.values()].sort((a, b) => {
    if (!a.name !== !b.name) return a.name ? -1 : 1;
    return (weight.get(b.name) ?? 0) - (weight.get(a.name) ?? 0) || a.name.localeCompare(b.name);
  });
}

/** The sub-counts of a card (kits, service kinds), largest first. */
export const subEntries = (card: Pick<NeedFilterSummary, "sub">) =>
  Object.entries(card.sub ?? {}).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
