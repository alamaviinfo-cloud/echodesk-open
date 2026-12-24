import type { MyTaskItem, MyTasksResponse, TaskDetail } from "~/types";
import type { CelebrateOrigin } from "~/composables/useCelebrate";
import { useMyTaskCounts } from "~/composables/useMyTaskCounts";
import { snoozeDate } from "~/utils/myTasks";
import { todayIso } from "~/utils/date";

/**
 * My tasks's data: the list (kept on screen while it refreshes), ticking off
 * and snoozing — both optimistic, both undoable from the toast — and the tab
 * badge counts that follow every change.
 */
export function useMyTaskList() {
  const { t } = useI18n();
  const api = useApi();
  const charity = useCharity();
  const toast = useToast();
  const fmt = useFormat();
  const { celebrateAt } = useCelebrate();
  const { refresh: refreshCounts } = useMyTaskCounts();

  const tasks = ref<MyTaskItem[]>([]);
  const loaded = ref(false);
  const loading = ref(false);
  const loadFailed = ref(false);
  const includeCompleted = ref(false);
  const charityId = computed(() => charity.current.value?.id);
  const base = () => `/charities/${charityId.value}`;

  // Tenant: a switch empties the list in the same tick and an answer asked for
  // the charity before is dropped, so one organization's tasks never show under another.
  let request = 0;
  watch(charityId, () => {
    request++;
    tasks.value = [];
    loaded.value = false;
    loadFailed.value = false;
  }, { flush: "sync" });

  /** After the first load the list stays on screen (dimmed) while it refreshes. */
  async function refresh() {
    if (!charityId.value || !charity.hasPermission("tasks.view")) return;
    const mine = ++request;
    loading.value = true;
    loadFailed.value = false;
    try {
      const res = await api.get<MyTasksResponse>(`${base()}/my-tasks?include_completed=${includeCompleted.value}`);
      if (mine !== request) return;
      tasks.value = res.results;
      loaded.value = true;
    } catch (err) {
      if (mine !== request) return;
      loadFailed.value = true;
      if (loaded.value) toast.error(api.resolveError(err));
    } finally {
      if (mine === request) loading.value = false;
    }
  }
  watch(charityId, (id) => { if (id) void refresh(); }, { immediate: true });
  watch(includeCompleted, () => refresh());

  function patchTask(id: string, fields: Partial<MyTaskItem>) {
    const task = tasks.value.find((x) => x.id === id);
    if (task) Object.assign(task, fields);
  }

  /**
   * The tick box or a right swipe. A swipe offers undo, since it is easy to do by accident. The glass design folds the row with its
   * own "Undo" instead of the confetti (`celebrate: false`).
   */
  async function setCompleted(
    task: MyTaskItem, completed: boolean, origin?: CelebrateOrigin, offerUndo = false, celebrate = true,
  ): Promise<boolean> {
    patchTask(task.id, { is_completed: completed });
    if (completed && celebrate) celebrateAt(origin);
    try {
      const detail = await api.post<TaskDetail>(`${base()}/tasks/${task.id}/complete`, { completed });
      // A recurring task spawns its next occurrence; fetch it quietly.
      if (completed && detail.recurrence !== "none") void refresh();
      void refreshCounts(true);
      if (offerUndo) {
        toast.success(completed ? t("daily.tasks.completed") : t("daily.tasks.reopened"), {
          action: { label: t("common.undo"), handler: () => void setCompleted(task, !completed) },
        });
      }
      return true;
    } catch (err) {
      patchTask(task.id, { is_completed: !completed });
      toast.error(api.resolveError(err));
      return false;
    }
  }

  /** "Ertele": to tomorrow (or a day after a later planned date), with undo. */
  async function snooze(task: MyTaskItem) {
    const previous = task.due_date;
    const next = snoozeDate(previous, todayIso());
    if (!(await saveDueDate(task, next))) return;
    toast.success(t("daily.tasks.snoozed", { title: task.title, date: fmt.date(next, "long") }), {
      action: { label: t("common.undo"), handler: () => void saveDueDate(task, previous) },
    });
  }

  async function saveDueDate(task: MyTaskItem, dueDate: string | null): Promise<boolean> {
    const before = task.due_date;
    patchTask(task.id, { due_date: dueDate });
    try {
      await api.patch(`${base()}/tasks/${task.id}`, { due_date: dueDate });
      void refreshCounts(true);
      return true;
    } catch (err) {
      patchTask(task.id, { due_date: before });
      toast.error(api.resolveError(err));
      return false;
    }
  }

  function applyDetail(detail: TaskDetail) {
    patchTask(detail.id, {
      title: detail.title, is_completed: detail.is_completed, priority: detail.priority, due_date: detail.due_date, labels: detail.labels,
    });
    void refreshCounts(true);
  }

  function remove(id: string) {
    tasks.value = tasks.value.filter((task) => task.id !== id);
    void refreshCounts(true);
  }

  return { tasks, loaded, loading, loadFailed, includeCompleted, charityId, refresh, setCompleted, snooze, applyDetail, remove };
}
