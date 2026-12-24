/**
 * Calendar-date helpers that stay in local time.
 *
 * `date.toISOString().slice(0, 10)` converts to UTC first, so in Türkiye
 * (UTC+3) local midnight becomes the *previous* day. `new Date("YYYY-MM-DD")`
 * has the mirror problem: it parses as UTC midnight. Always go through these.
 */

function pad(n: number): string {
  return String(n).padStart(2, "0");
}

/** Local calendar date of `date` as YYYY-MM-DD. */
export function toIsoDate(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function todayIso(): string {
  return toIsoDate(new Date());
}

/** "YYYY-MM-DD" → local midnight; full ISO timestamps are parsed as-is. */
export function parseIsoDate(value: string): Date {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (match) return new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return new Date(value);
}

export function addDaysIso(iso: string, days: number): string {
  const date = parseIsoDate(iso);
  date.setDate(date.getDate() + days);
  return toIsoDate(date);
}

/** Monday of the week containing `date`, as YYYY-MM-DD. */
export function startOfWeekIso(date: Date = new Date()): string {
  const copy = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  copy.setDate(copy.getDate() - ((copy.getDay() + 6) % 7));
  return toIsoDate(copy);
}

/** Whole calendar days from `from` to `to` (negative when `to` is earlier). */
export function daysBetween(from: string, to: string): number {
  const a = parseIsoDate(from.slice(0, 10));
  const b = parseIsoDate(to.slice(0, 10));
  return Math.round((b.getTime() - a.getTime()) / 86_400_000);
}

/** A person's age for a list or a chip: "~8" when it comes from a birth year alone (`age_estimated`), "" when unknown. */
export function ageText(age: number | null | undefined, estimated = false): string {
  if (age === null || age === undefined) return "";
  return estimated ? `~${age}` : String(age);
}
