import type {
  RecordResponsePage, ResponseDetail, ResponsePage, ResultsOut, SurveyDefinition, SurveyFilters, SurveyLang,
  SurveyListItem, SurveyOut, SurveyPurpose, SurveySettingsPatch, SurveyTemplate, LocalizedText, ResponseIn,
} from "~/types/surveys";

/** Query string of the result filters (empty values left out), plus any extra parameters. */
export function filterQuery(filters: SurveyFilters, extra: Record<string, string | number> = {}): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries({ ...filters, ...extra })) {
    if (value !== null && value !== undefined && value !== "") params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

export type SurveyAction = "open" | "close" | "regenerate-token" | "duplicate";
export type ResponseLinkPatch = Pick<ResponseIn, "beneficiary_id" | "household_id" | "location_label">;

/** The staff routes of the surveys module (`/charities/{id}/surveys…`), scoped to the open organization. */
export function useSurveysApi() {
  const api = useApi();
  const charity = useCharity();
  const org = () => `/charities/${charity.current.value?.id ?? ""}`;
  const base = () => `${org()}/surveys`;
  return {
    resolveError: api.resolveError,
    list: (query: { status?: string; purpose?: string; q?: string }) => api.get<SurveyListItem[]>(`${base()}${filterQuery({}, query)}`),
    create: (body: { title: LocalizedText; purpose: SurveyPurpose; languages?: SurveyLang[]; default_language?: SurveyLang; template?: SurveyTemplate }) =>
      api.post<SurveyOut>(base(), body),
    get: (id: string) => api.get<SurveyOut>(`${base()}/${id}`),
    patch: (id: string, body: SurveySettingsPatch) => api.patch<SurveyOut>(`${base()}/${id}`, body),
    saveDefinition: (id: string, body: { definition: SurveyDefinition; languages: SurveyLang[]; default_language: SurveyLang }) =>
      api.put<SurveyOut>(`${base()}/${id}/definition`, body),
    act: (id: string, action: SurveyAction) => api.post<SurveyOut>(`${base()}/${id}/${action}`),
    remove: (id: string) => api.delete<void>(`${base()}/${id}`),
    results: (id: string, filters: SurveyFilters) => api.get<ResultsOut>(`${base()}/${id}/results${filterQuery(filters)}`),
    responses: (id: string, filters: SurveyFilters, offset: number, limit: number) =>
      api.get<ResponsePage>(`${base()}/${id}/responses${filterQuery(filters, { offset, limit })}`),
    response: (id: string, responseId: string) => api.get<ResponseDetail>(`${base()}/${id}/responses/${responseId}`),
    relink: (id: string, responseId: string, body: ResponseLinkPatch) => api.patch<ResponseDetail>(`${base()}/${id}/responses/${responseId}`, body),
    removeResponse: (id: string, responseId: string) => api.delete<void>(`${base()}/${id}/responses/${responseId}`),
    exportFile: (id: string, filters: SurveyFilters, format: "csv" | "xlsx") => api.download(`${base()}/${id}/export${filterQuery(filters, { format })}`),
    forRecord: (query: Record<string, string | number>) => api.get<RecordResponsePage>(`${org()}/survey-responses${filterQuery({}, query)}`),
  };
}
