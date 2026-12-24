import { reactive } from "vue";
import type { AppNotification } from "~/types";
import { notificationTarget } from "~/utils/notifications";

/**
 * What a notification row can do in place: a task given to you or coming due can be ticked off and undone there; every
 * row with a page opens it with a verb that names it. The server decides who may complete a task (a refusal is a
 * toast); nothing here is kept between pages.
 */
const COMPLETABLE = new Set(["task_assigned", "task_due"]);

export type OpenVerb = "task" | "record";

export function openVerb(n: AppNotification): OpenVerb {
  return n.task_id ? "task" : "record";
}

export function canCompleteFrom(n: AppNotification): boolean {
  return COMPLETABLE.has(n.type) && !!n.task_id;
}

export function useNotificationRowActions(charityId: () => string | null | undefined) {
  const api = useApi();
  const toast = useToast();
  const done = reactive(new Set<string>());
  const busy = reactive(new Set<string>());

  async function setDone(n: AppNotification, completed: boolean) {
    const id = charityId();
    if (!id || !n.task_id || busy.has(n.id)) return;
    busy.add(n.id);
    try {
      await api.post(`/charities/${id}/tasks/${n.task_id}/complete`, { completed });
      if (completed) done.add(n.id);
      else done.delete(n.id);
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      busy.delete(n.id);
    }
  }

  return {
    done,
    busy,
    complete: (n: AppNotification) => setDone(n, true),
    undo: (n: AppNotification) => setDone(n, false),
    target: notificationTarget,
  };
}
