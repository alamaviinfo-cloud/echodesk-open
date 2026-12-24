import { computed, ref, type WritableComputedRef } from "vue";
import type { TaskAssigneeRef, TaskBoardDetail, TaskDetail, TaskListItem, TaskPriority } from "~/types";
import { daysBetween, todayIso } from "~/utils/date";
import { isClient } from "~/utils/env";

/** Tailwind needs literal class names — one entry per supported color. */
export const BOARD_COLORS: Record<string, string> = {
  blue: "bg-blue-50 text-blue-600",
  emerald: "bg-emerald-50 text-emerald-600",
  amber: "bg-amber-50 text-amber-600",
  rose: "bg-rose-50 text-rose-600",
  violet: "bg-violet-50 text-violet-600",
  cyan: "bg-cyan-50 text-cyan-600",
  orange: "bg-orange-50 text-orange-600",
  teal: "bg-teal-50 text-teal-600",
  slate: "bg-slate-100 text-slate-600",
};

/** Solid swatches for the board color picker (the tinted classes above are too pale to tell apart). */
export const BOARD_SWATCHES: Record<string, string> = {
  slate: "bg-slate-500",
  blue: "bg-blue-500",
  emerald: "bg-emerald-500",
  amber: "bg-amber-500",
  rose: "bg-rose-500",
  violet: "bg-violet-500",
  teal: "bg-teal-500",
  orange: "bg-orange-500",
  cyan: "bg-cyan-500",
};

export const LABEL_COLORS: Record<string, string> = {
  blue: "bg-blue-100 text-blue-700",
  emerald: "bg-emerald-100 text-emerald-700",
  amber: "bg-amber-100 text-amber-700",
  rose: "bg-rose-100 text-rose-700",
  violet: "bg-violet-100 text-violet-700",
  cyan: "bg-cyan-100 text-cyan-700",
  orange: "bg-orange-100 text-orange-700",
  teal: "bg-teal-100 text-teal-700",
  slate: "bg-slate-100 text-slate-700",
};

export const PRIORITY_CLASSES: Record<TaskPriority, string> = {
  low: "bg-slate-100 text-slate-600",
  normal: "bg-blue-50 text-blue-600",
  high: "bg-amber-100 text-amber-700",
  urgent: "bg-rose-100 text-rose-700",
};

export function boardColorClass(color: string): string {
  return BOARD_COLORS[color] ?? BOARD_COLORS.slate!;
}

export function labelColorClass(color: string): string {
  return LABEL_COLORS[color] ?? LABEL_COLORS.slate!;
}

/** Calendar-day difference between today and the due date, both in local time. */
export function daysUntilDue(dueDate: string): number {
  return daysBetween(todayIso(), dueDate);
}

export function isOverdue(dueDate: string | null, completed: boolean): boolean {
  if (!dueDate || completed) return false;
  return daysUntilDue(dueDate) < 0;
}

export type DueUrgency = "done" | "overdue" | "today" | "soon" | "upcoming" | "later";

export function dueUrgency(dueDate: string | null, completed: boolean): DueUrgency | null {
  if (!dueDate) return null;
  if (completed) return "done";
  const days = daysUntilDue(dueDate);
  if (days < 0) return "overdue";
  if (days === 0) return "today";
  if (days <= 2) return "soon";
  if (days <= 7) return "upcoming";
  return "later";
}

/** Warming color ladder as the deadline approaches — literal classes for Tailwind. */
export const DUE_CHIP_CLASSES: Record<DueUrgency, string> = {
  done: "bg-slate-50 text-slate-500",
  later: "bg-slate-50 text-slate-600",
  upcoming: "bg-amber-50 text-amber-700",
  soon: "bg-amber-100 text-amber-700",
  today: "bg-orange-100 text-orange-700",
  overdue: "bg-rose-100 text-rose-700",
};

// ── Board structure ──

export const BOARD_VIEWS = ["list", "kanban", "calendar"] as const;
export type BoardView = (typeof BOARD_VIEWS)[number];

export interface SectionGroup {
  /** null = tasks without a section. */
  id: string | null;
  name: string;
  tasks: TaskListItem[];
}

export function bySortOrder(a: TaskListItem, b: TaskListItem): number {
  return a.sort_order - b.sort_order || a.created_at.localeCompare(b.created_at);
}

/**
 * Top-level tasks grouped by section, in board order. The list and kanban views
 * share it so both agree on when the "No section" group appears: only when it
 * has tasks or the board has no sections at all.
 */
export function groupBySection(board: TaskBoardDetail, hideCompleted: boolean, noSectionName: string): SectionGroup[] {
  const visible = board.tasks.filter((task) => !task.parent_id && !(hideCompleted && task.is_completed));
  // A task pointing at another board's section would otherwise vanish from the
  // list while still counting in the board's totals; show it as unsectioned.
  const known = new Set(board.sections.map((section) => section.id));
  const sectionOf = (task: (typeof visible)[number]) => (task.section_id && known.has(task.section_id) ? task.section_id : null);
  const tasksOf = (sectionId: string | null) => visible.filter((task) => sectionOf(task) === sectionId).sort(bySortOrder);
  const groups: SectionGroup[] = [];
  const unsectioned = tasksOf(null);
  if (unsectioned.length || board.sections.length === 0) groups.push({ id: null, name: noSectionName, tasks: unsectioned });
  for (const section of board.sections) groups.push({ id: section.id, name: section.name, tasks: tasksOf(section.id) });
  return groups;
}

/** The fields of a board row that a task detail response can change. */
export function listFieldsFromDetail(detail: TaskDetail): Omit<TaskListItem, "sort_order"> {
  return {
    id: detail.id,
    board_id: detail.board_id,
    section_id: detail.section_id,
    parent_id: detail.parent_id,
    title: detail.title,
    is_completed: detail.is_completed,
    priority: detail.priority,
    start_date: detail.start_date,
    due_date: detail.due_date,
    assignees: detail.assignees,
    labels: detail.labels,
    subtask_count: detail.subtasks.length,
    subtask_done_count: detail.subtasks.filter((s) => s.is_completed).length,
    comment_count: detail.comments.length,
    attachment_count: detail.attachments.length,
    blocked_by_count: detail.blocked_by.length,
    created_at: detail.created_at,
  };
}

// ── Completion rights ──

/** What the completion rule needs from a board row (TaskListItem) or a full TaskDetail. */
export interface CompletableTask {
  assignees: TaskAssigneeRef[];
  /** Only the detail payload lists collaborators; rows don't. */
  collaborator_membership_ids?: string[];
}

/**
 * Mirrors the API: a task can be ticked off by tasks.manage holders (owners hold
 * every permission), its member assignees and its collaborators — nobody else.
 */
export function canCompleteTask(task: CompletableTask, membershipId: string | null | undefined, canManage: boolean): boolean {
  if (canManage) return true;
  if (!membershipId) return false;
  return (
    task.assignees.some((assignee) => assignee.membership_id === membershipId)
    || (task.collaborator_membership_ids ?? []).includes(membershipId)
  );
}

/** Duration of the completion checkbox pop (keep in sync with TaskCompleteToggle). */
export const CHECK_POP_MS = 320;

/**
 * Which task's checkbox should pop right now. Only the task that was just
 * completed animates, and only once — never every completed row on render.
 */
export function useCheckPop() {
  const poppingId = ref<string | null>(null);
  let timer: ReturnType<typeof setTimeout> | null = null;
  function pop(taskId: string) {
    if (timer) clearTimeout(timer);
    poppingId.value = taskId;
    timer = setTimeout(() => {
      poppingId.value = null;
      timer = null;
    }, CHECK_POP_MS);
  }
  return { poppingId, pop };
}

// ── URL state ──

/**
 * The open task kept in the URL (`?task=<id>`), so notifications and shared
 * links open it and the browser Back button closes it: opening pushes a history
 * entry, closing pops it again when it was ours (otherwise replaces). Outside a
 * router (unit tests) it is plain local state.
 */
export function useTaskQuery(param = "task"): WritableComputedRef<string | null> {
  let route: ReturnType<typeof useRoute> | null = null;
  let router: ReturnType<typeof useRouter> | null = null;
  try {
    route = useRoute();
    router = typeof useRouter === "function" ? useRouter() : null;
  } catch {
    route = null;
  }
  if (!route?.query || !router?.replace) {
    const local = ref<string | null>(null);
    return computed({ get: () => local.value, set: (value) => (local.value = value) });
  }

  const r = route;
  const rt = router;
  const read = () => {
    const raw = r.query[param];
    return typeof raw === "string" && raw ? raw : null;
  };

  return computed<string | null>({
    get: read,
    set(id) {
      const current = read();
      if (id === current) return;
      const query = { ...r.query };
      if (id) query[param] = id;
      else delete query[param];
      // Where the open task was asked to open (`focus=comments` from a mention) belongs to that task only.
      delete query.focus;
      if (id && !current) {
        void rt.push({ query });
        return;
      }
      if (!id && isClient) {
        // Closing a panel we opened: step back instead of stacking another entry.
        const back = (window.history.state as { back?: string } | null)?.back;
        if (back && back === rt.resolve({ query }).fullPath) {
          rt.back();
          return;
        }
      }
      void rt.replace({ query });
    },
  });
}
