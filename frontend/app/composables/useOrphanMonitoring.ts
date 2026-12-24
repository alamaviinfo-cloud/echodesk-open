import { toValue, type MaybeRefOrGetter } from "vue";
import type {
  GoalInput, GoalUpdate, OrphanGoal, OrphanTask, OrphanVisit, OrphanWellbeing, Supervision, SupervisionFileRow, TaskKind, TaskStatus,
  VisitInput, WellbeingInput,
} from "~/types/orphanWorkflow";

/**
 * Follow-up of orphan files (backend `api/orphans/monitoring.py`): visits, the optional wellbeing form (never part of
 * the score), the module's own tasks, the needs plan, the supervisor's lists and the visit plan. Reads need
 * `orphans.program`; writes `orphans.edit` / `orphans.edit_assigned` (closing a task also `orphans.decide`).
 */
export function useOrphanMonitoring(charityId?: MaybeRefOrGetter<string | undefined>) {
  const api = useApi();
  const charity = useCharity();
  const base = () => `/charities/${toValue(charityId) || charity.current.value?.id || ""}/orphans`;
  const file = (orphanId: string) => `${base()}/${orphanId}`;

  return {
    visits: (orphanId: string) => api.get<OrphanVisit[]>(`${file(orphanId)}/visits`),
    addVisit: (orphanId: string, body: VisitInput) => api.post<OrphanVisit>(`${file(orphanId)}/visits`, body),
    wellbeing: (orphanId: string) => api.get<OrphanWellbeing[]>(`${file(orphanId)}/wellbeing`),
    addWellbeing: (orphanId: string, body: WellbeingInput) => api.post<OrphanWellbeing>(`${file(orphanId)}/wellbeing`, body),

    tasks(filters: { status?: TaskStatus; kind?: TaskKind; mine?: boolean } = {}) {
      const params = new URLSearchParams({ status: filters.status ?? "open" });
      if (filters.kind) params.set("kind", filters.kind);
      if (filters.mine) params.set("mine", "true");
      return api.get<OrphanTask[]>(`${base()}/tasks?${params}`);
    },
    fileTasks: (orphanId: string) => api.get<OrphanTask[]>(`${file(orphanId)}/tasks`),
    closeTask: (orphanId: string, taskId: string, body: { status: "done" | "cancelled"; note: string }) =>
      api.post<OrphanTask>(`${file(orphanId)}/tasks/${taskId}/close`, body),

    goals: (orphanId: string) => api.get<OrphanGoal[]>(`${file(orphanId)}/goals`),
    addGoal: (orphanId: string, body: GoalInput) => api.post<OrphanGoal>(`${file(orphanId)}/goals`, body),
    updateGoal: (orphanId: string, goalId: string, body: GoalUpdate) => api.patch<OrphanGoal>(`${file(orphanId)}/goals/${goalId}`, body),
    goalsReviewDue: () => api.get<OrphanGoal[]>(`${base()}/goals/review-due`),

    supervision: (mine = false) => api.get<Supervision>(`${base()}/supervision${mine ? "?mine=true" : ""}`),
    /** Files whose next visit falls between the two days (at most 92 days apart). */
    visitPlan(start: string, end: string, mine = false) {
      const params = new URLSearchParams({ start, end });
      if (mine) params.set("mine", "true");
      return api.get<SupervisionFileRow[]>(`${base()}/visit-plan?${params}`);
    },
  };
}

