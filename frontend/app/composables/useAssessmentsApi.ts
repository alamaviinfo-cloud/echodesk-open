import type {
  AssessmentDetail, AssessmentIn, AssessmentListFilters, AssessmentPage, AssessmentRound, AssessmentSyncItem,
  AssessmentSyncResult, HouseholdAssessments, ImportCommit, ImportPreview, ImportRecord, NeedKey,
  NeedsList, NeedsSummary, RollbackOut, RoundIn,
} from "~/types/assessments";

export interface ExportOptions {
  format: "csv" | "xlsx";
  includeSensitive?: boolean;
  reason?: string;
}

/** The list filters, each also nullable (a cleared picker sends null), plus any other query parameters. */
type QueryValues = { [K in keyof AssessmentListFilters]?: AssessmentListFilters[K] | null } & Record<string, unknown>;

/** Query string of the list filters (empty and null values left out; booleans only when true). */
export function assessmentQuery(filters: QueryValues): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

/**
 * Household assessments (backend `api/assessments`) of the open organization: rounds, the
 * list and versions, roster decisions, the document reveal, the needs map, export and the table
 * import. Every call goes through `useApi` (errors are `error.assessments.*` codes).
 */
export function useAssessmentsApi() {
  const api = useApi();
  const charity = useCharity();
  const base = () => `/charities/${charity.current.value?.id ?? ""}`;
  const a = (path = "") => `${base()}/assessments${path}`;
  const r = (path = "") => `${base()}/assessment-rounds${path}`;

  function importForm(file: File, fields: Record<string, string | undefined>): FormData {
    const form = new FormData();
    form.append("file", file);
    for (const [key, value] of Object.entries(fields)) if (value !== undefined) form.append(key, value);
    return form;
  }

  return {
    resolveError: api.resolveError,

    rounds: () => api.get<AssessmentRound[]>(r()),
    round: (id: string) => api.get<AssessmentRound>(r(`/${id}`)),
    createRound: (body: RoundIn) => api.post<AssessmentRound>(r(), body),
    updateRound: (id: string, body: Partial<RoundIn>) => api.patch<AssessmentRound>(r(`/${id}`), body),
    deleteRound: (id: string) => api.delete<void>(r(`/${id}`)),

    list: (filters: AssessmentListFilters) => api.get<AssessmentPage>(a(assessmentQuery({ ...filters }))),
    get: (id: string) => api.get<AssessmentDetail>(a(`/${id}`)),
    create: (body: AssessmentIn) => api.post<AssessmentDetail>(a(), body),
    remove: (id: string) => api.delete<void>(a(`/${id}`)),
    resolveMember: (id: string, memberId: string, body: { action: "link" | "create"; beneficiary_id?: string }) =>
      api.post<{ id: string; beneficiary_id: string; match_status: string }>(a(`/${id}/members/${memberId}/resolve`), body),
    revealDocument: (id: string, reason: string) => api.post<{ document_number: string }>(a(`/${id}/reveal-document`), { reason }),
    household: (householdId: string) => api.get<HouseholdAssessments>(a(`/households/${householdId}`)),
    sync: (items: AssessmentSyncItem[]) => api.post<{ results: AssessmentSyncResult[] }>(a("/sync"), { items }),

    needs: (roundId?: string | null) => api.get<NeedsSummary>(a(`/needs${assessmentQuery({ round_id: roundId ?? undefined })}`)),
    needList: (key: NeedKey, params: { round_id?: string | null; region?: string | null; community?: string | null } = {}) =>
      api.get<NeedsList>(a(`/needs/${key}${assessmentQuery({ ...params })}`)),

    exportFile: (filters: AssessmentListFilters, options: ExportOptions) =>
      api.download(a(`/export${assessmentQuery({
        ...filters, page: undefined, format: options.format, include_sensitive: !!options.includeSensitive,
        reason: options.includeSensitive ? options.reason : undefined,
      })}`)),

    downloadTemplate: () => api.download(a("/import/template.xlsx")),
    importPreview: (file: File, roundId: string | null, mapping: (string | null)[] | null) =>
      api.postFile<ImportPreview>(a("/import/preview"), importForm(file, {
        round_id: roundId ?? undefined, mapping: mapping ? JSON.stringify(mapping) : undefined,
      })),
    // The file goes again with the commit (the server re-reads every row; rows never come back from the browser).
    importCommit: (file: File, roundId: string, mapping: (string | null)[] | null, dryRun: boolean) =>
      api.postFile<ImportCommit>(a("/import/commit"), importForm(file, {
        round_id: roundId, mapping: mapping ? JSON.stringify(mapping) : undefined, dry_run: dryRun ? "true" : "false",
      })),
    imports: () => api.get<ImportRecord[]>(a("/imports")),
    rollbackImport: (id: string) => api.post<RollbackOut>(a(`/imports/${id}/rollback`)),
  };
}

/** The list's URL filter model (`useQueryFilters`) as API filters: `round`, `todo` (consent missing), `review`. */
export function listFiltersFrom(model: Record<string, string | string[] | undefined>): AssessmentListFilters {
  const one = (key: string) => {
    const value = model[key];
    return (Array.isArray(value) ? value[0] : value) || undefined;
  };
  const page = Number(one("page"));
  return {
    q: one("q"), round_id: one("round"), region: one("region"), community: one("community"), intervention: one("intervention"),
    consent_missing: one("todo") === "1", needs_review: one("review") === "1", page: Number.isInteger(page) && page > 1 ? page : undefined,
  };
}
