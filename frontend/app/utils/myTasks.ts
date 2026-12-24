import type { MyTaskItem } from "~/types";
import { addDaysIso, daysBetween, parseIsoDate, startOfWeekIso } from "~/utils/date";

/** My tasks: buckets by due date, the filter chips over them, and the date maths of snooze / quick create. */
export type MyTaskGroupKey = "overdue" | "today" | "week" | "later" | "none";
export type MyTaskFilter = "overdue" | "today" | "week" | "all";

export const MY_TASK_FILTERS: MyTaskFilter[] = ["overdue", "today", "week", "all"];

export interface MyTaskGroup {
  key: MyTaskGroupKey;
  tasks: MyTaskItem[];
}

const GROUP_ORDER: MyTaskGroupKey[] = ["overdue", "today", "week", "later", "none"];

/** Calendar-day distance in local time, matching TaskDueChip's "Today" label. */
export function groupMyTasks(tasks: MyTaskItem[], today: string): MyTaskGroup[] {
  const buckets: Record<MyTaskGroupKey, MyTaskItem[]> = { overdue: [], today: [], week: [], later: [], none: [] };
  for (const task of tasks) {
    if (!task.due_date) {
      buckets.none.push(task);
      continue;
    }
    const days = daysBetween(today, task.due_date);
    if (days < 0 && !task.is_completed) buckets.overdue.push(task);
    else if (days === 0) buckets.today.push(task);
    else if (days <= 7) buckets.week.push(task); // includes completed past-due tasks
    else buckets.later.push(task);
  }
  return GROUP_ORDER.filter((key) => buckets[key].length).map((key) => ({ key, tasks: buckets[key] }));
}

/** Which groups a chip shows: "This week" = today and the next seven days. */
const FILTER_GROUPS: Record<MyTaskFilter, MyTaskGroupKey[]> = {
  overdue: ["overdue"],
  today: ["today"],
  week: ["today", "week"],
  all: GROUP_ORDER,
};

export function filterMyTaskGroups(groups: MyTaskGroup[], filter: MyTaskFilter): MyTaskGroup[] {
  const keys = FILTER_GROUPS[filter];
  return groups.filter((group) => keys.includes(group.key));
}

/** Open tasks behind each chip (completed ones don't need doing). */
export function myTaskFilterCounts(groups: MyTaskGroup[]): Record<MyTaskFilter, number> {
  const open = (keys: MyTaskGroupKey[]) =>
    groups.filter((g) => keys.includes(g.key)).reduce((sum, g) => sum + g.tasks.filter((task) => !task.is_completed).length, 0);
  return { overdue: open(FILTER_GROUPS.overdue), today: open(FILTER_GROUPS.today), week: open(FILTER_GROUPS.week), all: open(GROUP_ORDER) };
}

/** Snooze: tomorrow for late / today / undated tasks, otherwise one day later than planned. */
export function snoozeDate(dueDate: string | null, today: string): string {
  if (!dueDate || dueDate <= today) return addDaysIso(today, 1);
  return addDaysIso(dueDate, 1);
}

export type QuickDue = "today" | "tomorrow" | "week";
export const QUICK_DUE_CHOICES: QuickDue[] = ["today", "tomorrow", "week"];

/** Due date of a quick-create chip. "This week" = this Friday, or Sunday once Friday has come. */
export function quickDueDate(choice: QuickDue, today: string): string {
  if (choice === "today") return today;
  if (choice === "tomorrow") return addDaysIso(today, 1);
  const monday = startOfWeekIso(parseIsoDate(today));
  const friday = addDaysIso(monday, 4);
  return today < friday ? friday : addDaysIso(monday, 6);
}
