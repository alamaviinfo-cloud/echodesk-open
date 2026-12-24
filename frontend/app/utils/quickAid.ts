import { daysBetween, todayIso } from "~/utils/date";

/** The Distribution.AidType choices (backend `apps/beneficiaries/models.py`), in the order people pick them. */
export const AID_TYPES = [
  "food_parcel", "cash", "winter_kit", "hygiene_kit", "school_kit", "qurbani",
  "medical", "voucher", "rent_support", "shelter", "other",
] as const;
export type AidType = (typeof AID_TYPES)[number];

/** Aid within this many days is flagged, so nobody gets the same parcel twice by mistake. */
export const RECENT_AID_DAYS = 14;

/** What the distribution flow records about the aid itself. */
export interface QuickAidDraft {
  aidType: string;
  quantity: number;
  unit: string;
  /** Canonical amount string ("1500.50") or null. */
  value: string | null;
  note: string;
}

export function emptyAid(): QuickAidDraft {
  return { aidType: "food_parcel", quantity: 1, unit: "", value: null, note: "" };
}

/** Days since the last aid when it is recent enough to warn about, else null. */
export function recentAidDays(lastAidAt: string | null, today = todayIso()): number | null {
  if (!lastAidAt) return null;
  const days = daysBetween(lastAidAt, today);
  return days >= 0 && days <= RECENT_AID_DAYS ? days : null;
}
