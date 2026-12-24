import { addDaysIso, parseIsoDate, toIsoDate } from "~/utils/date";

/**
 * The Cam calendar frame's grid: Monday-first month weeks and the
 * keyboard moves of the one focusable day (←→ day, ↑↓ week, Home/End week start/end, PageUp/PageDown month).
 */

/**
 * One record on a day of the Cam calendar: brand = planned, problem = late (shape + colour), done = struck, waiting =
 * not decided yet (dashed, `/hr/calendar`'s pending leave), muted = a day mark such as a public holiday.
 */
export interface CalendarItem {
  id: string;
  /** ISO day. */
  date: string;
  title: string;
  tone: "brand" | "problem" | "done" | "waiting" | "muted";
}

/** First day of the month the ISO date falls in. */
export function monthStartIso(iso: string): string {
  const d = parseIsoDate(iso);
  return toIsoDate(new Date(d.getFullYear(), d.getMonth(), 1));
}

/** Monday on or before the ISO date. */
export function weekStartIso(iso: string): string {
  return addDaysIso(iso, -((parseIsoDate(iso).getDay() + 6) % 7));
}

export function sameMonth(a: string, b: string): boolean {
  return a.slice(0, 7) === b.slice(0, 7);
}

/** The weeks a month needs (4–6 rows of seven ISO days), Monday first. */
export function monthWeeks(monthIso: string): string[][] {
  const first = monthStartIso(monthIso);
  const start = weekStartIso(first);
  const d = parseIsoDate(first);
  const last = toIsoDate(new Date(d.getFullYear(), d.getMonth() + 1, 0));
  const weeks: string[][] = [];
  for (let day = start; day <= last; day = addDaysIso(day, 7)) {
    weeks.push(Array.from({ length: 7 }, (_, i) => addDaysIso(day, i)));
  }
  return weeks;
}

/** Same day of another month, kept inside it (31 Jan + 1 month = 28/29 Feb). */
export function addMonthsIso(iso: string, delta: number): string {
  const d = parseIsoDate(iso);
  const target = new Date(d.getFullYear(), d.getMonth() + delta, 1);
  const lastDay = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
  return toIsoDate(new Date(target.getFullYear(), target.getMonth(), Math.min(d.getDate(), lastDay)));
}

/** The day a grid key moves to, or null when the key is not a grid move. Left and right swap under RTL. */
export function stepDay(iso: string, key: string, rtl = false): string | null {
  const side = rtl ? -1 : 1;
  switch (key) {
    case "ArrowLeft": return addDaysIso(iso, -side);
    case "ArrowRight": return addDaysIso(iso, side);
    case "ArrowUp": return addDaysIso(iso, -7);
    case "ArrowDown": return addDaysIso(iso, 7);
    case "Home": return weekStartIso(iso);
    case "End": return addDaysIso(weekStartIso(iso), 6);
    case "PageUp": return addMonthsIso(iso, -1);
    case "PageDown": return addMonthsIso(iso, 1);
    default: return null;
  }
}

/** Where a month opens: today when it is in that month, else its first day. */
export function monthFocus(monthIso: string, today: string): string {
  return sameMonth(monthIso, today) ? today : monthStartIso(monthIso);
}
