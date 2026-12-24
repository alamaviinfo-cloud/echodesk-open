import { toValue, type MaybeRefOrGetter } from "vue";
import type {
  PhotoImportApproveResponse,
  PhotoImportDraft,
  PhotoImportDraftStatus,
  PhotoImportDraftSummary,
  PhotoImportLogRow,
  PhotoImportMode,
  PhotoImportPatchGroup,
  PhotoImportStatus,
  PhotoImportUploadInput,
  PhotoImportUploadResponse,
} from "~/types/photoImport";
import { pageName } from "~/utils/photoImport";

/**
 * The one client of `/charities/{id}/orphans/photo-import/…` (backend `api/photo_import`).
 * It caches nothing: page links are per viewer and expire, extracted values stay in the screen's memory. A file's
 * own name (often a child's name) never travels: each picked file is sent as `page-<n>.<extension>` (`pageName`).
 */
export function usePhotoImport(charityId?: MaybeRefOrGetter<string | undefined>) {
  const api = useApi();
  const charity = useCharity();
  const orgId = () => toValue(charityId) || charity.current.value?.id || "";
  const base = () => `/charities/${orgId()}/orphans/photo-import`;
  const draft = (id: string) => `${base()}/drafts/${id}`;

  function uploadForm(input: PhotoImportUploadInput): FormData {
    const form = new FormData();
    form.append("mode", input.mode);
    input.files.forEach((file, index) => form.append("files", file, pageName(file, index)));
    if (input.groups) form.append("groups", JSON.stringify(input.groups));
    if (input.round_id) form.append("round_id", input.round_id);
    if (input.orphan_id) form.append("orphan_id", input.orphan_id);
    if (input.doc_type) form.append("doc_type", input.doc_type);
    return form;
  }

  function draftsQuery(filter: { status?: PhotoImportDraftStatus | ""; mode?: PhotoImportMode | "" }) {
    const params = new URLSearchParams();
    if (filter.status) params.set("status", filter.status);
    if (filter.mode) params.set("mode", filter.mode);
    const query = params.toString();
    return query ? `${base()}/drafts?${query}` : `${base()}/drafts`;
  }

  return {
    resolveError: api.resolveError,
    status: () => api.get<PhotoImportStatus>(`${base()}/status`),
    setEnabled: (enabled: boolean) => api.put<PhotoImportStatus>(`${base()}/settings`, { enabled }),
    upload: (input: PhotoImportUploadInput, onProgress?: (fraction: number) => void) =>
      api.upload<PhotoImportUploadResponse>(`${base()}/uploads`, uploadForm(input), onProgress),
    drafts: (filter: { status?: PhotoImportDraftStatus | ""; mode?: PhotoImportMode | "" } = {}) =>
      api.get<PhotoImportDraftSummary[]>(draftsQuery(filter)),
    get: (id: string) => api.get<PhotoImportDraft>(draft(id)),
    save: (id: string, groups: PhotoImportPatchGroup[]) => api.patch<PhotoImportDraft>(draft(id), { groups }),
    approve: (id: string, onDuplicate?: "skip" | "create") =>
      api.post<PhotoImportApproveResponse>(`${draft(id)}/approve`, onDuplicate ? { on_duplicate: onDuplicate } : {}),
    reject: (id: string) => api.post<PhotoImportDraft>(`${draft(id)}/reject`, {}),
    retry: (id: string) => api.post<PhotoImportDraft>(`${draft(id)}/retry`, {}),
    remove: (id: string) => api.delete<void>(draft(id)),
    /** Newest first; `beforeId` pages back to rows older than that one. */
    accessLog: (limit = 100, beforeId?: number) =>
      api.get<PhotoImportLogRow[]>(`${base()}/access-log?limit=${limit}${beforeId ? `&before_id=${beforeId}` : ""}`),
  };
}
