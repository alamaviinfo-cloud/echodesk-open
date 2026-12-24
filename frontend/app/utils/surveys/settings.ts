import type { LocalizedText, SurveyOut, SurveyPurpose, SurveySettingsPatch } from "~/types/surveys";
import { isoToOrgInput, orgInputToIso } from "~/utils/orgTime";

/** The settings tab's editable copy of a survey (date-times as `datetime-local` values on the organization's clock). */
export interface SettingsForm {
  title: LocalizedText;
  description: LocalizedText;
  thank_you: LocalizedText;
  consent_text: LocalizedText;
  purpose: SurveyPurpose;
  internal_enabled: boolean;
  audience_role_ids: string[];
  audience_team_ids: string[];
  field_enabled: boolean;
  collector_ids: string[];
  public_enabled: boolean;
  anonymous: boolean;
  one_response_per_person: boolean;
  link_beneficiary: boolean;
  opens_at: string;
  closes_at: string;
  retention_days: number | null;
}

export const RETENTION_MIN = 30;
export const RETENTION_MAX = 3650;

/** ISO → "YYYY-MM-DDTHH:mm" on the organization's clock ("" for none). */
export function toLocalInput(iso: string | null, zone: string): string {
  return iso ? isoToOrgInput(iso, zone) : "";
}

/** "YYYY-MM-DDTHH:mm" read on the organization's clock → ISO, or null for empty/invalid. */
export function fromLocalInput(value: string, zone: string): string | null {
  return value ? orgInputToIso(value, zone) : null;
}

export function formFrom(survey: SurveyOut, zone: string): SettingsForm {
  return {
    title: { ...survey.title }, description: { ...survey.description }, thank_you: { ...survey.thank_you }, consent_text: { ...survey.consent_text },
    purpose: survey.purpose, internal_enabled: survey.internal_enabled, audience_role_ids: [...survey.audience_role_ids],
    audience_team_ids: [...survey.audience_team_ids], field_enabled: survey.field_enabled, collector_ids: survey.collectors.map((c) => c.id),
    public_enabled: survey.public_enabled, anonymous: survey.anonymous, one_response_per_person: survey.one_response_per_person,
    link_beneficiary: survey.link_beneficiary,
    opens_at: toLocalInput(survey.opens_at, zone), closes_at: toLocalInput(survey.closes_at, zone), retention_days: survey.retention_days,
  };
}

export function patchFrom(form: SettingsForm, zone: string): SurveySettingsPatch {
  return { ...form, opens_at: fromLocalInput(form.opens_at, zone), closes_at: fromLocalInput(form.closes_at, zone) };
}

export type SettingsProblem = "titleMissing" | "retentionRange" | "closesBeforeOpens";

/** What blocks saving (the server checks the same). A public link's missing consent text only blocks opening. */
export function settingsProblems(form: SettingsForm, defaultLang: keyof LocalizedText): Partial<Record<keyof SettingsForm, SettingsProblem>> {
  const problems: Partial<Record<keyof SettingsForm, SettingsProblem>> = {};
  if (!form.title[defaultLang]?.trim()) problems.title = "titleMissing";
  if (form.retention_days !== null && (form.retention_days < RETENTION_MIN || form.retention_days > RETENTION_MAX)) problems.retention_days = "retentionRange";
  if (form.opens_at && form.closes_at && form.closes_at <= form.opens_at) problems.closes_at = "closesBeforeOpens";
  return problems;
}
