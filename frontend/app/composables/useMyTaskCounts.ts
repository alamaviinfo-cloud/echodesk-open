import type { MyTaskCounts } from "~/types";
import { todayIso } from "~/utils/date";

/** Route changes within this window reuse the last numbers instead of asking again. */
const MIN_GAP_MS = 60_000;

/**
 * Open / overdue / due-today counts of my tasks for the Tasks tab badge
 * (`GET /my-tasks/counts`, no rows). Shared state: pages that tick tasks off call
 * `refresh(true)` so the badge follows at once.
 */
export function useMyTaskCounts() {
  const charity = useCharity();
  const counts = useState<MyTaskCounts | null>("myTasks:counts", () => null);
  const fetchedAt = useState<number>("myTasks:countsAt", () => 0);
  const fetchedFor = useState<string | null>("myTasks:countsCharity", () => null);

  async function refresh(force = false) {
    const id = charity.current.value?.id;
    if (!id || !charity.hasPermission("tasks.view")) {
      counts.value = null;
      return;
    }
    const sameCharity = fetchedFor.value === id;
    if (!force && sameCharity && Date.now() - fetchedAt.value < MIN_GAP_MS) return;
    if (!sameCharity) counts.value = null;
    fetchedAt.value = Date.now();
    fetchedFor.value = id;
    try {
      // The caller's local date: "overdue" must match what My tasks shows at night too.
      const next = await useApi().get<MyTaskCounts>(`/charities/${id}/my-tasks/counts?today=${todayIso()}`);
      if (charity.current.value?.id === id) counts.value = next;
    } catch {
      // Only a badge: keep the last numbers and try again on the next route change.
      fetchedAt.value = 0;
    }
  }

  return { counts, refresh };
}
