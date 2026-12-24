import type { SurveyListItem, SurveyOut, SurveyStatus } from "~/types/surveys";
import type { StatusFamily } from "~/utils/status";

/** The glass design's ring for a survey's state: a draft is an empty ring, an open survey active, a closed one struck through. */
export const SURVEY_FAMILY: Record<SurveyStatus, StatusFamily> = { draft: "draft", open: "active", closed: "closed" };

/** The ways a survey collects answers (internal, field, public link) in the list's order, as message keys. */
export function surveyModeKeys(survey: Pick<SurveyListItem, "internal_enabled" | "field_enabled" | "public_enabled">): string[] {
  const keys: string[] = [];
  if (survey.internal_enabled) keys.push("surveys.modes.internal");
  if (survey.field_enabled) keys.push("surveys.modes.field");
  if (survey.public_enabled) keys.push("surveys.modes.public");
  return keys;
}

/** A single survey read in the list row's shape (the glass panel shows either). */
export function surveyListRow(survey: SurveyOut): SurveyListItem {
  return {
    id: survey.id, title: survey.title, purpose: survey.purpose, status: survey.status, languages: survey.languages,
    default_language: survey.default_language, internal_enabled: survey.internal_enabled, field_enabled: survey.field_enabled,
    public_enabled: survey.public_enabled, response_count: survey.response_count, last_response_at: survey.last_response_at,
    version_number: survey.version.number, created_at: survey.created_at,
  };
}
