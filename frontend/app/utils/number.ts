/**
 * Parse a number typed by a person: "1.500,50" (tr), "1,500.50" (en),
 * "1500,5", "  36.25 ", "₺32.500", "32.500,00 TL". Returns null for empty or
 * unparseable input.
 *
 * With a single separator the locale decides: in Turkish "1.500" is fifteen
 * hundred, in English it is one and a half. Thousands groups must be whole
 * ("1.000.50" or "0.500" is a typo, never 100050 or 500): a malformed number
 * is refused rather than read as ten or a hundred times the amount.
 */
export function parseLocaleNumber(raw: string, locale = "en"): number | null {
  let text = raw.trim().replace(/\s| |'/g, "");
  const negative = text.startsWith("-");
  if (negative) text = text.slice(1);
  // A total pasted from a receipt carries its currency.
  text = text.replace(CURRENCY_LEAD, "").replace(CURRENCY_TAIL, "");
  if (!text) return null;
  if (!/^[\d.,]+$/.test(text)) return null;

  const lastDot = text.lastIndexOf(".");
  const lastComma = text.lastIndexOf(",");
  let integer: string;
  let fraction = "";
  if (lastDot >= 0 && lastComma >= 0) {
    const decimalAt = Math.max(lastDot, lastComma);
    const decimal = text[decimalAt]!;
    integer = text.slice(0, decimalAt);
    fraction = text.slice(decimalAt + 1);
    if (integer.includes(decimal)) return null;
    const groups = integer.split(decimal === "." ? "," : ".");
    if (!wholeGroups(groups)) return null;
    integer = groups.join("");
  } else if (lastComma >= 0 || lastDot >= 0) {
    const sep = lastComma >= 0 ? "," : ".";
    const parts = text.split(sep);
    const grouped = parts.length > 2 || (parts.length === 2 && parts[1]!.length === 3 && isGroupingSeparator(sep, locale));
    if (grouped) {
      if (!wholeGroups(parts)) return null;
      integer = parts.join("");
    } else {
      integer = parts[0]!;
      fraction = parts[1] ?? "";
    }
  } else {
    integer = text;
  }
  if (!integer && !fraction) return null;
  const value = Number(`${integer || "0"}.${fraction || "0"}`);
  if (!Number.isFinite(value)) return null;
  return negative ? -value : value;
}

const MARKS = "₺|TL|TRY|\\$|€|£|USD|EUR|GBP";
const CURRENCY_LEAD = new RegExp(`^(?:${MARKS})`, "i");
const CURRENCY_TAIL = new RegExp(`(?:${MARKS})$`, "i");

/** "1", "234", "567": a leading group of one to three digits (not a lone zero), then groups of exactly three. */
function wholeGroups(groups: string[]): boolean {
  const [first, ...rest] = groups;
  return !!first && first.length <= 3 && !(first.startsWith("0")) && rest.every((g) => /^\d{3}$/.test(g));
}

function isGroupingSeparator(sep: string, locale: string): boolean {
  return locale.startsWith("tr") ? sep === "." : sep === ",";
}

