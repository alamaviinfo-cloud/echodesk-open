export const DEFAULT_TIMEZONE = "UTC";

/**
 * Time zones the browser knows (falls back to a short list), always including `current`. UTC comes first,
 * then a zone the browser does not know, then the rest alphabetically.
 */
export function timezoneOptions(current: string): string[] {
  const intl = Intl as unknown as { supportedValuesOf?: (key: string) => string[] };
  const zones = intl.supportedValuesOf?.("timeZone") ?? [DEFAULT_TIMEZONE, "Europe/London", "Europe/Berlin", "Europe/Istanbul", "Asia/Dubai"];
  const rest = zones.filter((zone) => zone !== DEFAULT_TIMEZONE).sort();
  const unknown = current && current !== DEFAULT_TIMEZONE && !zones.includes(current) ? [current] : [];
  return [DEFAULT_TIMEZONE, ...unknown, ...rest];
}

// "İstanbul", "istanbul" and "new york" all find their zone: no accents, dotless ı as i, "_" and "/" as spaces.
const searchable = (text: string) =>
  text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ı/g, "i").replace(/[_/]/g, " ").toLowerCase();

/** The zones whose name contains every word of `query` (all of them for an empty query), in `zones`' order. */
export function filterTimezones(zones: string[], query: string): string[] {
  const words = searchable(query).split(/\s+/).filter(Boolean);
  if (!words.length) return zones;
  return zones.filter((zone) => {
    const name = searchable(zone);
    return words.every((word) => name.includes(word));
  });
}
