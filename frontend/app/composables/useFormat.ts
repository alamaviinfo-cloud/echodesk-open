import { computed } from "vue";
import { daysBetween, parseIsoDate, toIsoDate } from "~/utils/date";
import { useCharity } from "~/composables/useCharity";
import { dayInZone } from "~/utils/orgTime";
import { safeZone } from "~/utils/orgTime";

type Numeric = string | number | null | undefined;
type DateInput = string | Date | null | undefined;

function toNumber(value: Numeric): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

function toDate(value: DateInput): Date | null {
  if (!value) return null;
  const date = value instanceof Date ? value : parseIsoDate(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** The Intl tag of a UI language: Turkish, Arabic (dates in Arabic, Latin digits so numbers stay parseable) and English elsewhere. */
export function localeTag(locale: string): string {
  return ({ tr: "tr-TR", ar: "ar-u-nu-latn" } as Record<string, string>)[locale] ?? "en-GB";
}

/**
 * One place for number, money and date display, always in the UI language.
 * Date-only strings ("2026-10-09") are read as local dates, never UTC.
 *
 * Instants (timestamps from the API) are shown on the organization's clock (`Charity.timezone`), not the device's:
 * the team lives by the office's time, wherever a laptop is set. Before an organization is loaded
 * (sign-in, setup) the device's zone is used. The header says once when the two differ (`AppOrgZoneChip`).
 */
export function useFormat() {
  const { locale } = useI18n();
  const tag = computed(() => localeTag(locale.value));
  const charity = useCharity();
  /** The organization's IANA zone, or undefined (the device's) while none is loaded. */
  const zone = computed(() => {
    const own = charity.current.value?.timezone;
    return own ? safeZone(own) : undefined;
  });

  function number(value: Numeric, decimals = 0, maxDecimals = decimals): string {
    const n = toNumber(value);
    if (n === null) return "—";
    return new Intl.NumberFormat(tag.value, { minimumFractionDigits: decimals, maximumFractionDigits: maxDecimals }).format(n);
  }

  /**
   * Amount with its ISO code ("USD 1,234.50", "TRY 1.234,50"): symbols mixed
   * "US$" with "TRY" in one table, and "$" is ambiguous.
   * Unknown/custom codes fall back to "1.234,00 XYZ" (Intl only knows ISO 4217).
   */
  function money(value: Numeric, currency?: string | null, decimals = 2): string {
    const n = toNumber(value);
    if (n === null) return "—";
    if (currency) {
      try {
        return new Intl.NumberFormat(tag.value, {
          style: "currency",
          currency,
          currencyDisplay: "code",
          minimumFractionDigits: decimals,
          maximumFractionDigits: decimals,
        }).format(n);
      } catch {
        return `${number(n, decimals)} ${currency}`;
      }
    }
    return number(n, decimals);
  }

  /**
   * Currency name in the UI language ("Turkish Lira" / "Türk lirası"); seeded
   * names are stored in one language. Custom codes keep their stored name.
   */
  function currencyName(code: string, storedName = ""): string {
    try {
      const name = new Intl.DisplayNames([tag.value], { type: "currency", fallback: "none" }).of(code);
      if (name) return name.charAt(0).toLocaleUpperCase(tag.value) + name.slice(1);
    } catch {
      // Not an ISO 4217 code.
    }
    return storedName || code;
  }

  /** `value` is already a percentage (25 → "%25" in Turkish, "25%" in English). */
  function percent(value: Numeric, decimals = 0): string {
    const n = toNumber(value);
    if (n === null) return "—";
    return new Intl.NumberFormat(tag.value, { style: "percent", maximumFractionDigits: decimals }).format(n / 100);
  }

  function date(value: DateInput, style: "short" | "medium" | "long" = "medium"): string {
    const d = toDate(value);
    if (!d) return "—";
    // A calendar date is a local midnight: shifting it to another zone would move the day.
    const timeZone = typeof value === "string" && !DATE_ONLY.test(value) ? zone.value : undefined;
    return new Intl.DateTimeFormat(tag.value, { dateStyle: style, timeZone }).format(d);
  }

  function dateTime(value: DateInput): string {
    const d = toDate(value);
    if (!d) return "—";
    return new Intl.DateTimeFormat(tag.value, { dateStyle: "medium", timeStyle: "short", timeZone: zone.value }).format(d);
  }

  function time(value: DateInput): string {
    const d = toDate(value);
    if (!d) return "—";
    return new Intl.DateTimeFormat(tag.value, { timeStyle: "short", timeZone: zone.value }).format(d);
  }

  /** "3 days ago", "in 2 hours", "yesterday" — for timestamps and due dates. */
  function relative(value: DateInput, now: Date = new Date()): string {
    const d = toDate(value);
    if (!d) return "—";
    const rtf = new Intl.RelativeTimeFormat(tag.value, { numeric: "auto" });
    // A calendar date (deadline, trial end) counts whole days, not hours to its midnight.
    if (typeof value === "string" && DATE_ONLY.test(value)) {
      // "Today" is the organization's day: at 01:00 in Nairobi it can still be yesterday at the office.
      const days = daysBetween(zone.value ? dayInZone(now, zone.value) : toIsoDate(now), value);
      const dayUnits: Array<[Intl.RelativeTimeFormatUnit, number]> = [["year", 365], ["month", 30], ["week", 7]];
      for (const [unit, size] of dayUnits) {
        if (Math.abs(days) >= size) return rtf.format(Math.round(days / size), unit);
      }
      return rtf.format(days, "day");
    }
    const seconds = Math.round((d.getTime() - now.getTime()) / 1000);
    const units: Array<[Intl.RelativeTimeFormatUnit, number]> = [
      ["year", 31_536_000],
      ["month", 2_592_000],
      ["week", 604_800],
      ["day", 86_400],
      ["hour", 3_600],
      ["minute", 60],
    ];
    for (const [unit, size] of units) {
      if (Math.abs(seconds) >= size) return rtf.format(Math.round(seconds / size), unit);
    }
    return rtf.format(0, "minute");
  }

  return { tag, zone, number, money, currencyName, percent, date, dateTime, time, relative };
}
