/**
 * The organization's clock. `<input type="datetime-local">` has no zone: what a person types is the wall clock of the
 * organization (`Charity.timezone`), never the device's. These helpers turn that wall clock into the UTC instant the
 * API wants, and a stored instant back into the wall clock, whatever zone the device is in and across DST.
 *
 * Around a daylight-saving change they decide the way the backend does (Python's `fold=0`): a time the spring change
 * skips lands just after the gap (02:30 → 03:30 local), and a time that happens twice in autumn means its first
 * occurrence.
 */

export const DEFAULT_ZONE = "UTC";

/** The zone if this browser knows it, else the default (an unknown zone must not break a form). */
export function safeZone(zone: string | null | undefined): string {
  if (!zone) return DEFAULT_ZONE;
  try {
    new Intl.DateTimeFormat("en-GB", { timeZone: zone });
    return zone;
  } catch {
    return DEFAULT_ZONE;
  }
}

/** A moment shown in the organization's zone ("3 Nov 2026, 09:00"), whatever the device's zone. */
export function formatInZone(iso: string, zone: string, locale: string): string {
  const moment = new Date(iso);
  if (Number.isNaN(moment.getTime())) return "—";
  const tag = locale === "tr" ? "tr-TR" : locale === "ar" ? "ar" : "en-GB";
  return new Intl.DateTimeFormat(tag, { dateStyle: "medium", timeStyle: "short", timeZone: safeZone(zone) }).format(moment);
}

const INPUT = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/;
const DAY_MS = 86_400_000;

/** The zone's offset from UTC at an instant, in minutes (Istanbul: 180). */
export function zoneOffsetMinutes(zone: string, at: Date): number {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: safeZone(zone), year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
  }).formatToParts(at);
  const n = (type: Intl.DateTimeFormatPartTypes) => Number(parts.find((p) => p.type === type)?.value ?? 0);
  const asUtc = Date.UTC(n("year"), n("month") - 1, n("day"), n("hour"), n("minute"), n("second"));
  return Math.round((asUtc - Math.floor(at.getTime() / 1000) * 1000) / 60_000);
}

/** "UTC+03:00" / "UTC-04:00" / "UTC" for a zone at an instant. */
export function utcOffsetLabel(zone: string, at: Date = new Date()): string {
  const minutes = zoneOffsetMinutes(zone, at);
  if (minutes === 0) return "UTC";
  const abs = Math.abs(minutes);
  return `UTC${minutes < 0 ? "-" : "+"}${String(Math.floor(abs / 60)).padStart(2, "0")}:${String(abs % 60).padStart(2, "0")}`;
}

/** What a form says under its times: "Europe/Istanbul (UTC+03:00)". The offset is the one in force at `at`. */
export function zoneLabel(zone: string, at: Date = new Date()): string {
  const z = safeZone(zone);
  return z === "UTC" ? z : `${z} (${utcOffsetLabel(z, at)})`;
}

/**
 * A `datetime-local` value (`YYYY-MM-DDTHH:mm`, seconds allowed) read as the wall clock of `zone`, as an ISO UTC
 * instant (`...Z`). Null when empty, malformed or not a real calendar moment (`2026-02-30T10:00`).
 */
export function orgInputToIso(value: string, zone: string): string | null {
  const match = INPUT.exec(value ?? "");
  if (!match) return null;
  const [y, mo, d, h, mi, s] = [match[1], match[2], match[3], match[4], match[5], match[6] ?? "0"].map(Number) as [number, number, number, number, number, number];
  const wall = Date.UTC(y, mo - 1, d, h, mi, s);
  const check = new Date(wall);
  if (check.getUTCFullYear() !== y || check.getUTCMonth() !== mo - 1 || check.getUTCDate() !== d || check.getUTCHours() !== h || check.getUTCMinutes() !== mi) return null;
  const before = zoneOffsetMinutes(zone, new Date(wall - DAY_MS));
  const after = zoneOffsetMinutes(zone, new Date(wall + DAY_MS));
  const candidates = [...new Set([wall - before * 60_000, wall - after * 60_000])];
  const real = candidates.filter((c) => c + zoneOffsetMinutes(zone, new Date(c)) * 60_000 === wall);
  // Twice a day (autumn): the first. Never (spring gap): the offset from before the change, as the backend does.
  const instant = real.length ? Math.min(...real) : wall - before * 60_000;
  return new Date(instant).toISOString();
}

/** An instant (ISO string or Date) as the `datetime-local` value of `zone`'s wall clock; "" when invalid. */
export function isoToOrgInput(value: string | Date | null | undefined, zone: string): string {
  if (!value) return "";
  const at = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(at.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: safeZone(zone), year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).formatToParts(at);
  const p = (type: Intl.DateTimeFormatPartTypes) => parts.find((x) => x.type === type)?.value ?? "00";
  return `${p("year")}-${p("month")}-${p("day")}T${p("hour")}:${p("minute")}`;
}

/**
 * A stored instant in the organization's time ("3 Kas 2026 09:00"). When the device is in another zone the zone's
 * short name is added ("... GMT+3"), so nobody reads it as their own clock.
 */
export function formatOrgDateTime(iso: string | null | undefined, zone: string, locale: string, deviceZone?: string): string {
  if (!iso) return "—";
  const z = safeZone(zone);
  if (!deviceZone || deviceZone === z) return formatInZone(iso, z, locale);
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) return "—";
  const tag = locale === "tr" ? "tr-TR" : locale === "ar" ? "ar-u-nu-latn" : "en-GB";
  return new Intl.DateTimeFormat(tag, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZoneName: "short", timeZone: z }).format(at);
}

/** The device's IANA zone ("Africa/Nairobi"); "UTC" when the browser does not say. */
export function deviceZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

/** Whether two zones show a different clock at `at` (aliases such as Asia/Istanbul and Europe/Istanbul do not). */
export function zonesDiffer(a: string, b: string, at: Date = new Date()): boolean {
  return a !== b && zoneOffsetMinutes(a, at) !== zoneOffsetMinutes(b, at);
}

/** "GMT+3", "GMT+5:30", "GMT" — the short offset people read on clocks. */
export function gmtLabel(zone: string, at: Date = new Date()): string {
  const minutes = zoneOffsetMinutes(zone, at);
  if (minutes === 0) return "GMT";
  const abs = Math.abs(minutes);
  return `GMT${minutes < 0 ? "-" : "+"}${Math.floor(abs / 60)}${abs % 60 ? `:${String(abs % 60).padStart(2, "0")}` : ""}`;
}

/** The calendar day (`YYYY-MM-DD`) of an instant on `zone`'s clock. */
export function dayInZone(at: Date, zone: string): string {
  return isoToOrgInput(at, zone).slice(0, 10);
}
