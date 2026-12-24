import { toValue, type MaybeRefOrGetter } from "vue";
import type {
  CloseConcernInput, ConcernInput, ConcernStatus, ConcernUpdate, FollowUpInput, ProtectionConcern, ProtectionLogRow,
} from "~/types/orphanWorkflow";

/**
 * The sealed protection track (backend `api/orphans/protection_routes.py`): only `orphans.protection` holders, and
 * every call is written to its own access log. Callers check the permission BEFORE calling, so nobody else ever sends
 * a request that could tell a record exists (the server answers them the same 403 either way).
 */
export function useOrphanProtection(charityId?: MaybeRefOrGetter<string | undefined>) {
  const api = useApi();
  const charity = useCharity();
  const base = () => `/charities/${toValue(charityId) || charity.current.value?.id || ""}/orphans/protection`;

  return {
    allowed: () => charity.hasPermission("orphans.protection"),
    list: (status?: ConcernStatus) => api.get<ProtectionConcern[]>(status ? `${base()}?status=${status}` : base()),
    get: (concernId: string) => api.get<ProtectionConcern>(`${base()}/${concernId}`),
    create: (body: ConcernInput) => api.post<ProtectionConcern>(base(), body),
    update: (concernId: string, body: ConcernUpdate) => api.patch<ProtectionConcern>(`${base()}/${concernId}`, body),
    followUp: (concernId: string, body: FollowUpInput) => api.post<ProtectionConcern>(`${base()}/${concernId}/follow-ups`, body),
    close: (concernId: string, body: CloseConcernInput) => api.post<ProtectionConcern>(`${base()}/${concernId}/close`, body),
    reopen: (concernId: string) => api.post<ProtectionConcern>(`${base()}/${concernId}/reopen`),
    accessLog(options: { concernId?: string; limit?: number } = {}) {
      const params = new URLSearchParams();
      if (options.concernId) params.set("concern_id", options.concernId);
      if (options.limit) params.set("limit", String(options.limit));
      const query = params.toString();
      return api.get<ProtectionLogRow[]>(query ? `${base()}/access-log?${query}` : `${base()}/access-log`);
    },
  };
}

