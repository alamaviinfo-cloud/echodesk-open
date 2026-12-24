import { toValue, type MaybeRefOrGetter } from "vue";
import type {
  ApproveInput, DecisionOutcome, MotherRemarriedAnswer, OrphanDecision, OrphanScore, ProposalInput, WaitingList,
} from "~/types/orphanWorkflow";

/**
 * The four-eyes workflow of an orphan file (backend `api/orphans/workflow_routes.py`):
 * submit and proposals (the file's editors and decide holders), approve / return / decline (`orphans.decide`, never the
 * preparer), cancel (the preparer), the priority score and the waiting list. Nothing here decides by score.
 */
export function useOrphanDecisions(charityId?: MaybeRefOrGetter<string | undefined>) {
  const api = useApi();
  const charity = useCharity();
  const base = () => `/charities/${toValue(charityId) || charity.current.value?.id || ""}/orphans`;
  const decision = (decisionId: string, action: string) => `${base()}/decisions/${decisionId}/${action}`;

  return {
    list(options: { outcome?: DecisionOutcome | null; limit?: number } = {}) {
      const params = new URLSearchParams();
      if (options.outcome) params.set("outcome", options.outcome);
      if (options.limit) params.set("limit", String(options.limit));
      const query = params.toString();
      return api.get<OrphanDecision[]>(query ? `${base()}/decisions?${query}` : `${base()}/decisions`);
    },
    ofFile: (orphanId: string) => api.get<OrphanDecision[]>(`${base()}/${orphanId}/decisions`),
    submit: (orphanId: string, note = "") => api.post<OrphanDecision>(`${base()}/${orphanId}/submit`, { note }),
    propose: (orphanId: string, body: ProposalInput) => api.post<OrphanDecision>(`${base()}/${orphanId}/proposals`, body),
    approve: (decisionId: string, body: ApproveInput) => api.post<OrphanDecision>(decision(decisionId, "approve"), body),
    sendBack: (decisionId: string, note: string) => api.post<OrphanDecision>(decision(decisionId, "return"), { note }),
    decline: (decisionId: string, note: string) => api.post<OrphanDecision>(decision(decisionId, "decline"), { note }),
    cancel: (decisionId: string) => api.post<OrphanDecision>(decision(decisionId, "cancel")),
    motherRemarried: (orphanId: string, note = "") => api.post<MotherRemarriedAnswer>(`${base()}/${orphanId}/mother-remarried`, { note }),
    score: (orphanId: string) => api.get<OrphanScore>(`${base()}/${orphanId}/score`),
    waitingList: (limit = 500) => api.get<WaitingList>(`${base()}/waiting-list?limit=${limit}`),
  };
}

