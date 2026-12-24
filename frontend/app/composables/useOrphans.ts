import { toValue, type MaybeRefOrGetter } from "vue";
import type {
  AccessLogRow,
  ConsentInput,
  CustomFieldInput,
  CustomFieldPatch,
  DocumentInput,
  DuplicateCandidate,
  DuplicateCheckInput,
  FileLink,
  HouseholdMember,
  HouseholdOption,
  ImportBatch,
  ImportOptions,
  ExistingMode,
  ImportPreview,
  ImportResult,
  MediaUpdateInput,
  MediaUploadInput,
  OpenItem,
  OrphanConsent,
  OrphanCreateInput,
  OrphanCustomField,
  OrphanDetail,
  OrphanDocument,
  OrphanDocumentType,
  OrphanFilters,
  OrphanHealth,
  OrphanHistory,
  OrphanIdentity,
  OrphanMedia,
  OrphanPage,
  OrphanSettings,
  OrphanUpdateInput,
  PersonRef,
  SettingsInput,
  StatusInput,
  StepUpResult,
  StepUpStatus,
} from "~/types/orphans";
import { activeStaff, fileWorkers, orphanListQuery, type StaffMemberRow } from "~/utils/orphans";

interface ExportOptions {
  includeIdentity?: boolean;
  reason?: string;
}

/**
 * The one client of `/charities/{id}/orphans/…`. Identity and health come back from POSTs
 * and are the caller's to keep in component memory only; nothing here caches them.
 */
export function useOrphans(charityId?: MaybeRefOrGetter<string | undefined>) {
  const api = useApi();
  const charity = useCharity();
  const orgId = () => toValue(charityId) || charity.current.value?.id || "";
  const base = () => `/charities/${orgId()}/orphans`;
  const file = (orphanId: string) => `${base()}/${orphanId}`;
  const withQuery = (path: string, query: string) => (query ? `${path}?${query}` : path);

  /** Safe fields by default; identity columns need identity + step-up + a reason (≥ 5 characters). */
  function exportUrl(options: ExportOptions = {}) {
    const params = new URLSearchParams();
    if (options.includeIdentity) params.set("include_identity", "true");
    if (options.reason) params.set("reason", options.reason);
    return withQuery(`${base()}/export.xlsx`, params.toString());
  }

  function form(fields: Record<string, string | Blob | null | undefined>): FormData {
    const body = new FormData();
    for (const [key, value] of Object.entries(fields)) if (value !== null && value !== undefined && value !== "") body.append(key, value);
    return body;
  }

  const fields = () => `${base()}/custom-fields`;

  return {
    // ── the organization's own fields ──
    customFields: (counts = false) => api.get<OrphanCustomField[]>(counts ? `${fields()}?counts=true` : fields()),
    createCustomField: (body: CustomFieldInput) => api.post<OrphanCustomField>(fields(), body),
    updateCustomField: (id: string, body: CustomFieldPatch) => api.patch<OrphanCustomField>(`${fields()}/${id}`, body),
    removeCustomField: (id: string) => api.delete<void>(`${fields()}/${id}`),
    reorderCustomFields: (ids: string[]) => api.put<OrphanCustomField[]>(`${fields()}/order`, { ids }),
    // ── files ──
    list: (filters: OrphanFilters, init?: { signal?: AbortSignal }) =>
      api.get<OrphanPage>(withQuery(base(), orphanListQuery(filters)), init),
    get: (orphanId: string) => api.get<OrphanDetail>(file(orphanId)),
    create: (body: OrphanCreateInput) => api.post<OrphanDetail>(base(), body),
    update: (orphanId: string, body: OrphanUpdateInput) => api.patch<OrphanDetail>(file(orphanId), body),
    setStatus: (orphanId: string, body: StatusInput) => api.post<OrphanDetail>(`${file(orphanId)}/status`, body),
    remove: (orphanId: string) => api.delete<void>(file(orphanId)),
    async duplicateCheck(body: DuplicateCheckInput): Promise<DuplicateCandidate[]> {
      return (await api.post<{ candidates: DuplicateCandidate[] }>(`${base()}/duplicate-check`, body)).candidates;
    },
    history: (orphanId: string) => api.get<OrphanHistory>(`${file(orphanId)}/history`),

    // ── protected reads (each one is written to the access log) ──
    openIdentity: (orphanId: string) => api.post<OrphanIdentity>(`${file(orphanId)}/identity`),
    openHealth: (orphanId: string) => api.post<OrphanHealth>(`${file(orphanId)}/health`),
    stepUpStatus: () => api.get<StepUpStatus>(`${base()}/step-up`),
    stepUp: (body: { password?: string; code?: string }) => api.post<StepUpResult>(`${base()}/step-up`, body),
    lockStepUp: () => api.delete<void>(`${base()}/step-up`),

    // ── documents ──
    documents: (orphanId: string) => api.get<OrphanDocument[]>(`${file(orphanId)}/documents`),
    updateDocument: (orphanId: string, type: OrphanDocumentType, body: DocumentInput) =>
      api.put<OrphanDocument[]>(`${file(orphanId)}/documents/${type}`, body),
    uploadDocument: (orphanId: string, type: OrphanDocumentType, upload: File, onProgress?: (fraction: number) => void) =>
      api.upload<OrphanDocument[]>(`${file(orphanId)}/documents/${type}/file`, form({ file: upload }), onProgress),
    removeDocumentFile: (orphanId: string, type: OrphanDocumentType) => api.delete<OrphanDocument[]>(`${file(orphanId)}/documents/${type}/file`),
    openDocument: (orphanId: string, type: OrphanDocumentType) => api.post<FileLink>(`${file(orphanId)}/documents/${type}/open`),

    // ── images ──
    media: (orphanId: string) => api.get<OrphanMedia[]>(`${file(orphanId)}/media`),
    uploadMedia: (orphanId: string, input: MediaUploadInput, onProgress?: (fraction: number) => void) =>
      api.upload<OrphanMedia>(
        `${file(orphanId)}/media`,
        form({
          file: input.file, kind: input.kind, captured_on: input.captured_on, expires_on: input.expires_on,
          consent_id: input.consent_id, note: input.note,
        }),
        onProgress,
      ),
    updateMedia: (orphanId: string, mediaId: string, body: MediaUpdateInput) => api.patch<OrphanMedia>(`${file(orphanId)}/media/${mediaId}`, body),
    deleteMedia: (orphanId: string, mediaId: string) => api.delete<void>(`${file(orphanId)}/media/${mediaId}`),

    // ── consents ──
    consents: (orphanId: string) => api.get<OrphanConsent[]>(`${file(orphanId)}/consents`),
    addConsent: (orphanId: string, body: ConsentInput) => api.post<OrphanConsent>(`${file(orphanId)}/consents`, body),
    withdrawConsent: (orphanId: string, consentId: string, reason: string) =>
      api.post<OrphanConsent>(`${file(orphanId)}/consents/${consentId}/withdraw`, { reason }),

    // ── organization-wide ──
    settings: () => api.get<OrphanSettings>(`${base()}/settings`),
    saveSettings: (body: SettingsInput) => api.put<OrphanSettings>(`${base()}/settings`, body),
    openItems: () => api.get<OpenItem[]>(`${base()}/open-items`),
    missingDocuments: () => api.get<OpenItem[]>(`${base()}/missing-documents`),
    accessLog(options: { orphanId?: string; limit?: number } = {}) {
      const params = new URLSearchParams();
      if (options.orphanId) params.set("orphan_id", options.orphanId);
      if (options.limit) params.set("limit", String(options.limit));
      return api.get<AccessLogRow[]>(withQuery(`${base()}/access-log`, params.toString()));
    },
    exportUrl,
    exportXlsx: (options: ExportOptions = {}) => api.download(exportUrl(options)),

    // ── table import ──
    importTemplate: () => api.download(`${base()}/import/template.xlsx`, "child-files-import-template.xlsx"),
    importPreview: (upload: File, mapping?: (string | null)[], onExisting: ExistingMode = "skip") =>
      api.upload<ImportPreview>(
        `${base()}/import/preview`,
        form({ file: upload, mapping: mapping?.length ? JSON.stringify(mapping) : null, options: JSON.stringify({ on_existing: onExisting }) }),
      ),
    importCommit: (upload: File, mapping: (string | null)[], options: ImportOptions) =>
      api.upload<ImportResult>(
        `${base()}/import/commit`,
        form({ file: upload, mapping: mapping.length ? JSON.stringify(mapping) : null, options: JSON.stringify(options) }),
      ),
    importBatches: () => api.get<ImportBatch[]>(`${base()}/imports`),
    rollbackImport: (importId: string) => api.post<ImportBatch>(`${base()}/imports/${importId}/rollback`),

    /** Active staff (`members.view`; ids are user ids): a goal's responsible person. */
    async staff(): Promise<PersonRef[]> {
      return activeStaff(await api.get<StaffMemberRow[]>(`/charities/${orgId()}/members`));
    },
    /** Staff who may be a file's responsible worker (`members.view`; roles are readable by every member). */
    async workers(): Promise<PersonRef[]> {
      const [members, roles] = await Promise.all([
        api.get<StaffMemberRow[]>(`/charities/${orgId()}/members`),
        api.get<{ id: string; permissions: string[] }[]>(`/rbac/charities/${orgId()}/roles`).catch(() => null),
      ]);
      return fileWorkers(members, roles);
    },

    // ── households (beneficiaries module, for the create flow) ──
    async households(q: string): Promise<HouseholdOption[]> {
      const params = new URLSearchParams({ limit: "20" });
      if (q.trim()) params.set("q", q.trim());
      return (await api.get<{ count: number; results: HouseholdOption[] }>(`/charities/${orgId()}/households?${params}`)).results;
    },
    async householdMembers(householdId: string): Promise<HouseholdMember[]> {
      return (await api.get<{ members?: HouseholdMember[] }>(`/charities/${orgId()}/households/${householdId}`)).members ?? [];
    },
  };
}

