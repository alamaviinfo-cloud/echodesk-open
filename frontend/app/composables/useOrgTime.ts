import { computed } from "vue";
import { formatOrgDateTime, isoToOrgInput, orgInputToIso, zoneLabel } from "~/utils/orgTime";
import { DEFAULT_ZONE, safeZone } from "~/utils/orgTime";

/**
 * The organization's clock for forms with a date and time (see `utils/orgTime.ts`): the zone of the current
 * organization, the label every such form shows ("Europe/Istanbul (UTC+03:00)"), and the conversions between a
 * `datetime-local` value and the instant the API stores.
 */
export function useOrgTime() {
  const charity = useCharity();
  const { locale } = useI18n();
  const deviceZone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const zone = computed(() => safeZone(charity.current.value?.timezone || DEFAULT_ZONE));
  const label = computed(() => zoneLabel(zone.value));
  return {
    zone,
    label,
    deviceZone,
    /** `datetime-local` value (org wall clock) → ISO UTC, or null. */
    toIso: (input: string) => orgInputToIso(input, zone.value),
    /** An instant → `datetime-local` value in the org's wall clock. */
    toInput: (value: string | Date | null | undefined) => isoToOrgInput(value, zone.value),
    /** An instant for display, in the org's time. */
    dateTime: (iso: string | null | undefined) => formatOrgDateTime(iso, zone.value, locale.value, deviceZone),
  };
}
